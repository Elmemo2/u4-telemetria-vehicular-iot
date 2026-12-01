package com.example.eva2.data.model

import com.google.gson.annotations.SerializedName

data class CommandRequest(
    @SerializedName("target")
    val target: String,
    @SerializedName("value")
    val value: Int = 1
)
