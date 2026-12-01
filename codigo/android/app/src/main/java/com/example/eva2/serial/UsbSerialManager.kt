package com.example.eva2.serial

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbManager
import android.os.Build
import com.hoho.android.usbserial.driver.UsbSerialDriver
import com.hoho.android.usbserial.driver.UsbSerialPort
import com.hoho.android.usbserial.driver.UsbSerialProber
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.IOException

class UsbSerialManager(private val context: Context) {
    private val usbManager = context.getSystemService(Context.USB_SERVICE) as UsbManager
    private val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private var port: UsbSerialPort? = null
    private var readJob: Job? = null

    var onLine: ((String) -> Unit)? = null
    var onStatus: ((String) -> Unit)? = null

    fun listDevices(): List<UsbSerialDriver> {
        return UsbSerialProber.getDefaultProber().findAllDrivers(usbManager)
    }

    fun connect(driver: UsbSerialDriver, onResult: (Boolean) -> Unit) {
        val device = driver.device
        if (usbManager.hasPermission(device)) {
            open(driver, onResult)
            return
        }

        val permissionIntent = PendingIntent.getBroadcast(
            context,
            0,
            Intent(ACTION_USB_PERMISSION).setPackage(context.packageName),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE
        )

        val receiver = object : BroadcastReceiver() {
            override fun onReceive(receiverContext: Context?, intent: Intent?) {
                if (intent?.action != ACTION_USB_PERMISSION) return
                try {
                    context.unregisterReceiver(this)
                } catch (_: IllegalArgumentException) {
                    // Ya estaba desregistrado.
                }
                if (intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false)) {
                    open(driver, onResult)
                } else {
                    onStatus?.invoke("Permiso USB denegado")
                    onResult(false)
                }
            }
        }

        val filter = IntentFilter(ACTION_USB_PERMISSION)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            context.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            context.registerReceiver(receiver, filter)
        }
        usbManager.requestPermission(device, permissionIntent)
    }

    private fun open(driver: UsbSerialDriver, onResult: (Boolean) -> Unit) {
        try {
            val connection = usbManager.openDevice(driver.device)
                ?: throw IOException("No se pudo abrir el dispositivo USB")
            val serialPort = driver.ports.firstOrNull()
                ?: throw IOException("El dispositivo no expone un puerto serial")
            serialPort.open(connection)
            serialPort.setParameters(
                115200,
                8,
                UsbSerialPort.STOPBITS_1,
                UsbSerialPort.PARITY_NONE
            )
            try {
                serialPort.dtr = false
                serialPort.rts = false
            } catch (_: Exception) {
                // Algunos chips no soportan DTR/RTS.
            }
            port = serialPort
            onStatus?.invoke("Conectado a ${driver.device.deviceName}")
            onResult(true)
            startReading()
        } catch (error: Exception) {
            onStatus?.invoke("Error al conectar: ${error.message}")
            onResult(false)
        }
    }

    private fun startReading() {
        readJob?.cancel()
        readJob = scope.launch {
            val buffer = ByteArray(1024)
            val line = StringBuilder()
            while (isActive) {
                val current = port ?: break
                try {
                    val read = current.read(buffer, 1000)
                    if (read > 0) {
                        for (index in 0 until read) {
                            val char = buffer[index].toInt().toChar()
                            when (char) {
                                '\n' -> {
                                    val text = line.toString().trim()
                                    line.clear()
                                    if (text.isNotEmpty()) {
                                        withContext(Dispatchers.Main) { onLine?.invoke(text) }
                                    }
                                }
                                '\r' -> Unit
                                else -> line.append(char)
                            }
                        }
                    }
                } catch (_: IOException) {
                    break
                }
            }
        }
    }

    fun send(line: String): Boolean {
        val current = port ?: return false
        return try {
            current.write((line + "\n").toByteArray(), 1000)
            true
        } catch (_: IOException) {
            false
        }
    }

    fun disconnect() {
        readJob?.cancel()
        try {
            port?.close()
        } catch (_: Exception) {
            // Ignorar.
        }
        port = null
        onStatus?.invoke("Desconectado")
    }

    companion object {
        const val ACTION_USB_PERMISSION = "com.example.eva2.USB_PERMISSION"
    }
}
