package com.example.eva2.data.model

import com.google.gson.annotations.SerializedName

data class AuthResponse(
    val success: Boolean,
    val message: String,
    val user: User? = null,
    val token: String? = null,
    @SerializedName("access_token")
    val accessToken: String? = null
)
