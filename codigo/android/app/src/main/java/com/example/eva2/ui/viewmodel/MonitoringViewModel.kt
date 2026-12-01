package com.example.eva2.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.eva2.data.model.VehicleData
import com.example.eva2.data.repository.ApiVehicleRepository
import com.example.eva2.data.repository.VehicleRepository
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface MonitoringUiState {
    object Loading : MonitoringUiState
    data class Success(
        val vehicleData: VehicleData,
        val isOffline: Boolean,
        val lastUpdated: Long,
        val source: String
    ) : MonitoringUiState

    data class Error(val message: String) : MonitoringUiState
}

class MonitoringViewModel(
    private val vehicleRepository: VehicleRepository = ApiVehicleRepository()
) : ViewModel() {

    private val _uiState = MutableStateFlow<MonitoringUiState>(MonitoringUiState.Loading)
    val uiState: StateFlow<MonitoringUiState> = _uiState.asStateFlow()

    init {
        startVehicleMonitoring()
    }

    private fun startVehicleMonitoring() {
        viewModelScope.launch {
            while (true) {
                fetchVehicleData()
                delay(POLL_INTERVAL_MS)
            }
        }
    }

    fun loadVehicleData() {
        viewModelScope.launch {
            fetchVehicleData()
        }
    }

    private suspend fun fetchVehicleData() {
        if (_uiState.value !is MonitoringUiState.Success) {
            _uiState.value = MonitoringUiState.Loading
        }

        val result = vehicleRepository.getVehicleData()
        result.onSuccess { data ->
            _uiState.value = MonitoringUiState.Success(
                vehicleData = data,
                isOffline = data.offline || data.source == "cache",
                lastUpdated = if (data.timestamp > 0) {
                    data.timestamp
                } else {
                    System.currentTimeMillis()
                },
                source = data.source
            )
        }.onFailure { exception ->
            val current = _uiState.value
            if (current is MonitoringUiState.Success) {
                _uiState.value = current.copy(isOffline = true, source = "none")
            } else {
                val errorMessage = exception.message?.takeIf { it.isNotBlank() }
                    ?: "No se pudo conectar con el servidor. Verifica tu conexión WiFi."
                _uiState.value = MonitoringUiState.Error(errorMessage)
            }
        }
    }

    companion object {
        private const val POLL_INTERVAL_MS = 10_000L
    }
}
