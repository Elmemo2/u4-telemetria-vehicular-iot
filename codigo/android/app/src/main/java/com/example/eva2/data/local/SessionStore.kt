package com.example.eva2.data.local

import android.content.Context

class SessionStore(context: Context) {
    private val prefs = context.applicationContext
        .getSharedPreferences("u4_session", Context.MODE_PRIVATE)

    var baseUrl: String
        get() = prefs.getString(KEY_BASE_URL, DEFAULT_BASE_URL) ?: DEFAULT_BASE_URL
        set(value) {
            prefs.edit().putString(KEY_BASE_URL, normalize(value)).apply()
        }

    var token: String?
        get() = prefs.getString(KEY_TOKEN, null)
        set(value) {
            prefs.edit().putString(KEY_TOKEN, value).apply()
        }

    fun clearToken() {
        prefs.edit().remove(KEY_TOKEN).apply()
    }

    companion object {
        const val DEFAULT_BASE_URL = "https://rkamr9kuq5.execute-api.us-east-1.amazonaws.com/"
        private const val KEY_BASE_URL = "base_url"
        private const val KEY_TOKEN = "jwt_token"

        fun normalize(url: String): String {
            val trimmed = url.trim()
            return when {
                trimmed.isEmpty() -> DEFAULT_BASE_URL
                trimmed.endsWith("/") -> trimmed
                else -> "$trimmed/"
            }
        }
    }
}
