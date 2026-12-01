package com.example.eva2

import android.app.Application
import com.example.eva2.data.AppContainer
import com.example.eva2.data.remote.ApiConfig

class Eva3Application : Application() {
    override fun onCreate() {
        super.onCreate()
        AppContainer.init(this)
        ApiConfig.init(this)
    }
}
