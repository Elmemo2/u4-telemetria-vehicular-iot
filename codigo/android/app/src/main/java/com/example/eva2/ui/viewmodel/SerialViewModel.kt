package com.example.eva2.ui.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import com.example.eva2.serial.SerialProtocol
import com.example.eva2.serial.UsbSerialManager
import com.hoho.android.usbserial.driver.UsbSerialDriver
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class SerialUiState(
    val deviceNames: List<String> = emptyList(),
    val connected: Boolean = false,
    val status: String = "Desconectado",
    val log: List<String> = emptyList()
)

class SerialViewModel(application: Application) : AndroidViewModel(application) {
    private val manager = UsbSerialManager(application)
    private var drivers: List<UsbSerialDriver> = emptyList()
    private var sequence = 0

    private val _uiState = MutableStateFlow(SerialUiState())
    val uiState: StateFlow<SerialUiState> = _uiState.asStateFlow()

    init {
        manager.onStatus = { message ->
            _uiState.update { it.copy(status = message) }
        }
        manager.onLine = { line ->
            _uiState.update { it.copy(log = (it.log + "RX: $line").takeLast(200)) }
        }
    }

    fun refreshDevices() {
        drivers = manager.listDevices()
        _uiState.update { state ->
            state.copy(deviceNames = drivers.map { it.device.deviceName })
        }
        if (drivers.isEmpty()) {
            _uiState.update { it.copy(status = "No se detectan dispositivos USB serial") }
        }
    }

    fun connect(index: Int) {
        val driver = drivers.getOrNull(index) ?: return
        manager.connect(driver) { ok ->
            _uiState.update { it.copy(connected = ok) }
        }
    }

    fun disconnect() {
        manager.disconnect()
        _uiState.update { it.copy(connected = false) }
    }

    fun send(cmd: String, value: Int = 0) {
        sequence++
        val id = "c-$sequence"
        val line = SerialProtocol.command(id, cmd, value)
        val sent = manager.send(line)
        _uiState.update { state ->
            state.copy(
                log = (state.log + if (sent) "TX: $line" else "TX falló: $line").takeLast(200)
            )
        }
    }

    fun ping() = send("PING")

    fun getStatus() = send("GET_STATUS")

    override fun onCleared() {
        manager.disconnect()
        super.onCleared()
    }
}
