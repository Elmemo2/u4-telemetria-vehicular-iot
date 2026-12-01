package com.example.eva2.data.repository

import com.example.eva2.data.AppContainer
import com.example.eva2.data.local.TelemetryCache
import com.example.eva2.data.model.VehicleData
import com.example.eva2.data.model.VehicleHistory
import com.example.eva2.data.remote.ApiConfig
import com.example.eva2.data.remote.ApiService
import retrofit2.HttpException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

class ApiVehicleRepository(
    private val apiService: ApiService = ApiConfig.apiService,
    private val cache: TelemetryCache? = if (AppContainer.isReady()) {
        AppContainer.telemetryCache
    } else {
        null
    }
) : VehicleRepository {

    override suspend fun getVehicleData(): Result<VehicleData> {
        return try {
            val data = apiService.getVehicleStatus()
            cache?.saveLatest(data)
            Result.success(data)
        } catch (e: SocketTimeoutException) {
            cachedOrError(
                "Tiempo de espera agotado al conectar con el servidor. Inténtalo nuevamente."
            )
        } catch (e: ConnectException) {
            cachedOrError("No se pudo conectar con el servidor. Verifica tu conexión WiFi.")
        } catch (e: UnknownHostException) {
            cachedOrError("No se pudo conectar con el servidor. Verifica tu conexión WiFi.")
        } catch (e: HttpException) {
            cachedOrError("No se pudieron obtener los datos del vehículo desde el servidor.")
        } catch (e: IOException) {
            cachedOrError("No se pudo conectar con el servidor. Verifica tu conexión WiFi.")
        } catch (e: Exception) {
            cachedOrError("No se pudo conectar con el servidor. Inténtalo nuevamente.")
        }
    }

    override suspend fun getVehicleHistory(limit: Int): Result<List<VehicleHistory>> {
        return try {
            val history = apiService.getVehicleHistory(limit)
            cache?.saveHistory(history)
            Result.success(history)
        } catch (e: SocketTimeoutException) {
            cachedHistoryOrError(
                "Tiempo de espera agotado al conectar con el servidor. Inténtalo nuevamente."
            )
        } catch (e: ConnectException) {
            cachedHistoryOrError("No se pudo conectar con el servidor. Verifica tu conexión WiFi.")
        } catch (e: UnknownHostException) {
            cachedHistoryOrError("No se pudo conectar con el servidor. Verifica tu conexión WiFi.")
        } catch (e: HttpException) {
            cachedHistoryOrError("No se pudo obtener el historial de telemetría desde el servidor.")
        } catch (e: IOException) {
            cachedHistoryOrError("No se pudo conectar con el servidor. Verifica tu conexión WiFi.")
        } catch (e: Exception) {
            cachedHistoryOrError("No se pudo obtener el historial de telemetría. Inténtalo nuevamente.")
        }
    }

    private fun cachedOrError(message: String): Result<VehicleData> {
        val cached = cache?.getLatest()
        return if (cached != null) {
            Result.success(cached.copy(source = "cache", offline = true))
        } else {
            Result.failure(Exception(message))
        }
    }

    private fun cachedHistoryOrError(message: String): Result<List<VehicleHistory>> {
        val cached = cache?.getHistory() ?: emptyList()
        return if (cached.isNotEmpty()) {
            Result.success(cached)
        } else {
            Result.failure(Exception(message))
        }
    }
}
