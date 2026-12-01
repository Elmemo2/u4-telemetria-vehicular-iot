package com.example.eva2.data.remote

import android.content.Context
import com.example.eva2.data.local.SessionStore
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

object ApiConfig {
    private lateinit var sessionStore: SessionStore

    @Volatile
    private var retrofit: Retrofit? = null

    fun init(context: Context) {
        if (!::sessionStore.isInitialized) {
            sessionStore = SessionStore(context.applicationContext)
        }
    }

    val baseUrl: String
        get() = if (::sessionStore.isInitialized) {
            sessionStore.baseUrl
        } else {
            SessionStore.DEFAULT_BASE_URL
        }

    fun updateBaseUrl(url: String) {
        sessionStore.baseUrl = url
        retrofit = null
    }

    val apiService: ApiService
        get() = getRetrofit().create(ApiService::class.java)

    private fun getRetrofit(): Retrofit {
        val current = retrofit
        if (current != null) return current

        synchronized(this) {
            val cached = retrofit
            if (cached != null) return cached

            val client = OkHttpClient.Builder()
                .addInterceptor(AuthInterceptor(sessionStore))
                .build()

            val created = Retrofit.Builder()
                .baseUrl(sessionStore.baseUrl)
                .client(client)
                .addConverterFactory(GsonConverterFactory.create())
                .build()
            retrofit = created
            return created
        }
    }
}
