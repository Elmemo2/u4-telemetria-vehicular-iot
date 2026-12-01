package com.example.eva2.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.eva2.data.AppContainer
import com.example.eva2.data.model.CommandRequest
import com.example.eva2.data.remote.ApiConfig
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class CommandUiState(
    val message: String? = null,
    val isLoading: Boolean = false,
    val lastStatus: String? = null,
    val lastTransport: String? = null
)

class CommandViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(CommandUiState())
    val uiState: StateFlow<CommandUiState> = _uiState.asStateFlow()

    private val api get() = ApiConfig.apiService

    init {
        flushQueue()
    }

    fun sendAlertCommand() {
        send(CommandRequest(target = "alert", value = 1))
    }

    fun ping() {
        send(CommandRequest(target = "ping", value = 0))
    }

    private fun send(request: CommandRequest) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, message = null)
            try {
                val response = api.sendCommand(request)
                _uiState.value = CommandUiState(
                    message = "Comando ${response.status} (${response.transport ?: "sin transporte"})",
                    isLoading = false,
                    lastStatus = response.status,
                    lastTransport = response.transport
                )
            } catch (error: Exception) {
                if (AppContainer.isReady()) {
                    AppContainer.commandQueue.enqueue(request)
                }
                _uiState.value = CommandUiState(
                    message = "Sin conexión: comando en cola",
                    isLoading = false,
                    lastStatus = "queued"
                )
            }
        }
    }

    fun flushQueue() {
        viewModelScope.launch {
            if (!AppContainer.isReady()) return@launch
            val queue = AppContainer.commandQueue
            for (item in queue.pending()) {
                try {
                    api.sendCommand(item.request)
                    queue.remove(item.id)
                } catch (_: Exception) {
                    break
                }
            }
        }
    }
}
