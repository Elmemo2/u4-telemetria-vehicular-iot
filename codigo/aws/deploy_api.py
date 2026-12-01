"""Despliega la API de U4 en Lambda + API Gateway (Etapa 4C).

Crea o actualiza:

- Funcion Lambda `u4-api` (Python) con el codigo de aws/lambda/api/.
- Rol de ejecucion (LabRole si confia en lambda.amazonaws.com; si no, uno propio).
- API Gateway HTTP API con las rutas /api/health, /api/register, /api/login,
  /api/vehicle/status y /api/vehicle/history.
- Throttling en API Gateway para login y registro.

Uso (desde la raiz del entregable):
    python codigo\\aws\\deploy_api.py
    python codigo\\aws\\deploy_api.py --device-id esp32-u4-01

El secreto JWT se toma de la variable de entorno JWT_SECRET_KEY o, si no esta,
de codigo/.env; se guarda como variable de entorno de la funcion. No se imprime.

Credenciales: AWS Academy (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY /
AWS_SESSION_TOKEN) o ~/.aws/credentials.
"""

import argparse
import io
import json
import os
import sys
import time
import zipfile
from pathlib import Path
from typing import Optional

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
except ImportError:
    raise SystemExit(
        "Falta boto3. Instala boto3 en el Python que ejecuta el script."
    )

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
LAMBDA_DIR = BASE_DIR / "lambda" / "api"
# El repositorio DynamoDB vive junto al Lambda: el paquete es autocontenido y
# no depende del codigo legado.
REPO_DIR = LAMBDA_DIR

REGION = "us-east-1"
FUNCTION_NAME = "u4-api"
API_NAME = "u4-api"
ROLE_NAME = "U4-Api-Lambda-Role"
TABLE_NAME = "u4_telemetry"
USERS_TABLE = "u4_users"
DEVICE_ID = "esp32-u4-01"
RUNTIMES = ["python3.12", "python3.11", "python3.10"]
FRESH_WINDOW_S = "120"
JWT_TTL_S = "43200"
PASSWORD_ITERATIONS = "600000"

TRUST_POLICY = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }
    ],
}

CORS = {
    "AllowOrigins": ["*"],
    "AllowMethods": ["GET", "POST", "OPTIONS"],
    "AllowHeaders": ["Content-Type", "Authorization"],
    "MaxAge": 3600,
}

RUTAS = [
    "GET /api/health",
    "POST /api/register",
    "POST /api/login",
    "GET /api/vehicle/status",
    "GET /api/vehicle/history",
    "OPTIONS /api/health",
    "OPTIONS /api/register",
    "OPTIONS /api/login",
    "OPTIONS /api/vehicle/status",
    "OPTIONS /api/vehicle/history",
]


def leer_jwt_secret() -> str:
    """Lee JWT_SECRET_KEY del entorno o de codigo/.env, sin imprimirlo."""
    desde_entorno = os.environ.get("JWT_SECRET_KEY", "").strip()
    if desde_entorno:
        return desde_entorno

    env = PROJECT_DIR / ".env"
    if not env.exists():
        return ""
    for linea in env.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if linea.startswith("JWT_SECRET_KEY="):
            return linea.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def construir_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(LAMBDA_DIR / "lambda_function.py", "lambda_function.py")
        # Se empaqueta el mismo modulo que usa Flask: contrato identico.
        zf.write(REPO_DIR / "dynamodb_repo.py", "dynamodb_repo.py")
        zf.write(REPO_DIR / "users_repo.py", "users_repo.py")
    return buffer.getvalue()


def trust_allows(role: dict, servicio: str) -> bool:
    documento = role.get("AssumeRolePolicyDocument", {})
    if isinstance(documento, str):
        documento = json.loads(documento)
    for statement in documento.get("Statement", []):
        principal = statement.get("Principal", {})
        servicios = principal.get("Service", [])
        if isinstance(servicios, str):
            servicios = [servicios]
        if servicio in servicios:
            return True
    return False


def asegurar_rol(iam, table_arn: str, users_table_arn: str, account: str) -> str:
    try:
        lab = iam.get_role(RoleName="LabRole")["Role"]
        if trust_allows(lab, "lambda.amazonaws.com"):
            print("  rol: LabRole (ya confia en lambda.amazonaws.com)")
            return lab["Arn"]
        print("  LabRole no confia en lambda; se usa un rol propio")
    except ClientError as error:
        if error.response["Error"]["Code"] != "NoSuchEntity":
            raise

    try:
        rol = iam.get_role(RoleName=ROLE_NAME)["Role"]
        print(f"  rol existente: {ROLE_NAME}")
    except ClientError as error:
        if error.response["Error"]["Code"] != "NoSuchEntity":
            raise
        rol = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(TRUST_POLICY),
            Description="Ejecuta la API de lectura de U4",
        )["Role"]
        print(f"  rol creado: {ROLE_NAME}")
        # El rol nuevo tarda unos segundos en ser utilizable por Lambda.
        time.sleep(8)

    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="U4-Api-Permisos",
        PolicyDocument=json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": [
                            "logs:CreateLogGroup",
                            "logs:CreateLogStream",
                            "logs:PutLogEvents",
                        ],
                        "Resource": f"arn:aws:logs:{REGION}:{account}:*",
                    },
                    {
                        "Effect": "Allow",
                        "Action": [
                            "dynamodb:Query",
                            "dynamodb:GetItem",
                            "dynamodb:PutItem",
                        ],
                        "Resource": [table_arn, users_table_arn],
                    },
                ],
            }
        ),
    )
    print("  politica del rol actualizada")
    return rol["Arn"]


def crear_o_actualizar_funcion(lam, role_arn: str, entorno: dict) -> str:
    codigo = construir_zip()
    print(f"  paquete: {len(codigo)} B")

    existente = None
    try:
        existente = lam.get_function(FunctionName=FUNCTION_NAME)
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    if existente:
        lam.update_function_code(FunctionName=FUNCTION_NAME, ZipFile=codigo)
        # Esperar a que termine la actualizacion de codigo antes de tocar config.
        for _ in range(30):
            estado = lam.get_function(FunctionName=FUNCTION_NAME)["Configuration"]
            if estado.get("LastUpdateStatus") in (None, "Successful"):
                break
            time.sleep(2)
        lam.update_function_configuration(
            FunctionName=FUNCTION_NAME,
            Runtime=existente["Configuration"]["Runtime"],
            Handler="lambda_function.handler",
            Role=role_arn,
            Environment={"Variables": entorno},
            Timeout=10,
            MemorySize=256,
        )
        print(f"  funcion actualizada: {FUNCTION_NAME}")
        return existente["Configuration"]["FunctionArn"]

    ultimo_error: Optional[Exception] = None
    for runtime in RUNTIMES:
        try:
            respuesta = lam.create_function(
                FunctionName=FUNCTION_NAME,
                Runtime=runtime,
                Role=role_arn,
                Handler="lambda_function.handler",
                Code={"ZipFile": codigo},
                Timeout=10,
                MemorySize=256,
                Environment={"Variables": entorno},
                Publish=True,
            )
            print(f"  funcion creada: {FUNCTION_NAME} ({runtime})")
            return respuesta["FunctionArn"]
        except ClientError as error:
            ultimo_error = error
            if error.response["Error"]["Code"] != "InvalidParameterValueException":
                raise
    raise RuntimeError(f"No se pudo crear la funcion: {ultimo_error}")


def asegurar_api(apigw, lambda_arn: str, account: str) -> str:
    api_id = None
    for api in apigw.get_apis().get("Items", []):
        if api.get("Name") == API_NAME:
            api_id = api["ApiId"]
            break

    if api_id is None:
        api_id = apigw.create_api(
            Name=API_NAME,
            ProtocolType="HTTP",
            CorsConfiguration=CORS,
        )["ApiId"]
        print(f"  API creada: {api_id}")
    else:
        apigw.update_api(ApiId=api_id, CorsConfiguration=CORS)
        print(f"  API existente: {api_id}")

    integraciones = apigw.get_integrations(ApiId=api_id).get("Items", [])
    integracion = next(
        (i for i in integraciones if i.get("IntegrationUri") == lambda_arn), None
    )
    if integracion is None:
        integracion = apigw.create_integration(
            ApiId=api_id,
            IntegrationType="AWS_PROXY",
            IntegrationUri=lambda_arn,
            PayloadFormatVersion="2.0",
        )
    integracion_id = integracion["IntegrationId"]

    existentes = {
        r["RouteKey"] for r in apigw.get_routes(ApiId=api_id).get("Items", [])
    }
    for ruta in RUTAS:
        if ruta in existentes:
            continue
        apigw.create_route(
            ApiId=api_id,
            RouteKey=ruta,
            Target=f"integrations/{integracion_id}",
        )
        print(f"  ruta: {ruta}")

    try:
        apigw.create_stage(ApiId=api_id, StageName="$default", AutoDeploy=True)
        print("  stage $default creado")
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConflictException":
            raise

    # Limita el abuso de login/registro sin afectar las lecturas normales.
    try:
        apigw.update_stage(
            ApiId=api_id,
            StageName="$default",
            AutoDeploy=True,
            DefaultRouteSettings={
                "ThrottlingBurstLimit": 50,
                "ThrottlingRateLimit": 20,
            },
            RouteSettings={
                "POST /api/login": {
                    "ThrottlingBurstLimit": 5,
                    "ThrottlingRateLimit": 2,
                },
                "POST /api/register": {
                    "ThrottlingBurstLimit": 3,
                    "ThrottlingRateLimit": 1,
                },
            },
        )
        print("  throttling: login 2 req/s (burst 5), registro 1 req/s (burst 3)")
    except ClientError as error:
        print(f"  aviso: no se pudo configurar throttling: {error}")

    try:
        boto3.client("lambda", region_name=REGION).add_permission(
            FunctionName=FUNCTION_NAME,
            StatementId="apigateway-invoke",
            Action="lambda:InvokeFunction",
            Principal="apigateway.amazonaws.com",
            SourceArn=f"arn:aws:execute-api:{REGION}:{account}:{api_id}/*/*",
        )
        print("  permiso de API Gateway agregado")
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceConflictException":
            raise

    return f"https://{api_id}.execute-api.{REGION}.amazonaws.com"


def main() -> int:
    global FUNCTION_NAME

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--function", default=FUNCTION_NAME)
    parser.add_argument("--table", default=TABLE_NAME)
    parser.add_argument("--users-table", default=USERS_TABLE)
    parser.add_argument("--device-id", default=DEVICE_ID)
    args = parser.parse_args()

    FUNCTION_NAME = args.function

    lam = boto3.client("lambda", region_name=REGION)
    iam = boto3.client("iam")
    apigw = boto3.client("apigatewayv2", region_name=REGION)
    dynamodb = boto3.client("dynamodb", region_name=REGION)
    sts = boto3.client("sts")

    jwt_secret = leer_jwt_secret()
    if not jwt_secret:
        # No sobrescribir un secreto ya configurado con una cadena vacia.
        try:
            actual = (
                lam.get_function_configuration(FunctionName=FUNCTION_NAME)
                .get("Environment", {})
                .get("Variables", {})
                .get("JWT_SECRET_KEY", "")
            )
        except ClientError:
            actual = ""
        if actual:
            jwt_secret = actual
            print("JWT_SECRET_KEY: se conserva el valor actual de la funcion.")
        else:
            print("Aviso: no se encontro JWT_SECRET_KEY en codigo/.env.")
            print("La API respondera 401 hasta configurarla.")

    try:
        account = sts.get_caller_identity()["Account"]
        table_arn = dynamodb.describe_table(TableName=args.table)["Table"]["TableArn"]
        users_table_arn = dynamodb.describe_table(TableName=args.users_table)["Table"][
            "TableArn"
        ]
        print(f"Cuenta {account}, tabla {args.table}, usuarios {args.users_table}")

        print("Rol de la funcion:")
        role_arn = asegurar_rol(iam, table_arn, users_table_arn, account)

        entorno = {
            "TABLE_NAME": args.table,
            "USERS_TABLE": args.users_table,
            "DEVICE_ID": args.device_id,
            "JWT_SECRET_KEY": jwt_secret,
            "JWT_TTL_S": JWT_TTL_S,
            "PASSWORD_ITERATIONS": PASSWORD_ITERATIONS,
            "FRESH_WINDOW_S": FRESH_WINDOW_S,
            # AWS_REGION lo inyecta Lambda: no se puede definir como variable
            # propia (el servicio la rechaza como clave reservada).
        }

        print("Funcion Lambda:")
        lambda_arn = crear_o_actualizar_funcion(lam, role_arn, entorno)

        print("API Gateway:")
        url = asegurar_api(apigw, lambda_arn, account)

    except NoCredentialsError:
        print("No se pudieron usar las credenciales de AWS.")
        print("Carga AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_SESSION_TOKEN")
        print("desde AWS Academy -> AWS Details -> AWS CLI, o usa ~/.aws/credentials.")
        return 1
    except (ClientError, BotoCoreError) as error:
        print(f"Error de AWS: {error}")
        return 1

    print("\nListo. URL base para la app Android:")
    print(f"  {url}/")
    print("\nPrueba rapida:")
    print(f'  curl "{url}/api/health"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
