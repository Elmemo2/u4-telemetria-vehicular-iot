package com.example.eva2.data

import android.content.Context
import com.example.eva2.data.local.AppDatabaseHelper
import com.example.eva2.data.local.CommandQueue
import com.example.eva2.data.local.SessionStore
import com.example.eva2.data.local.TelemetryCache

object AppContainer {
    private var initialized = false

    lateinit var databaseHelper: AppDatabaseHelper
        private set
    lateinit var telemetryCache: TelemetryCache
        private set
    lateinit var commandQueue: CommandQueue
        private set
    lateinit var sessionStore: SessionStore
        private set

    fun init(context: Context) {
        if (initialized) return
        val appContext = context.applicationContext
        sessionStore = SessionStore(appContext)
        databaseHelper = AppDatabaseHelper(appContext)
        telemetryCache = TelemetryCache(databaseHelper)
        commandQueue = CommandQueue(databaseHelper)
        initialized = true
    }

    fun isReady(): Boolean = initialized
}
