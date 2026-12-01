package com.example.eva2.data.model

import com.google.gson.annotations.SerializedName

data class CommandResponse(
    @SerializedName("commandId")
    val commandId: String,
    @SerializedName("status")
    val status: String,
    @SerializedName("transport")
    val transport: String? = null,
    @SerializedName("detail")
    val detail: String? = null
)
