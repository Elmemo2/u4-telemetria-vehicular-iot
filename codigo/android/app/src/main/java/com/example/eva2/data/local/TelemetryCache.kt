package com.example.eva2.data.local

import android.content.ContentValues
import com.example.eva2.data.model.VehicleData
import com.example.eva2.data.model.VehicleHistory
import com.google.gson.Gson

class TelemetryCache(
    private val helper: AppDatabaseHelper
) {
    private val gson = Gson()

    fun saveLatest(data: VehicleData, updatedAt: Long = System.currentTimeMillis()) {
        val values = ContentValues().apply {
            put("device_id", "esp32-eva3-01")
            put("payload", gson.toJson(data))
            put("updated_at", updatedAt)
        }
        helper.writableDatabase.insertWithOnConflict(
            "telemetry_cache",
            null,
            values,
            android.database.sqlite.SQLiteDatabase.CONFLICT_REPLACE
        )
    }

    fun getLatest(): VehicleData? {
        helper.readableDatabase.query(
            "telemetry_cache",
            arrayOf("payload"),
            null,
            null,
            null,
            null,
            "updated_at DESC",
            "1"
        ).use { cursor ->
            if (!cursor.moveToFirst()) return null
            return gson.fromJson(cursor.getString(0), VehicleData::class.java)
        }
    }

    fun saveHistory(items: List<VehicleHistory>) {
        val db = helper.writableDatabase
        db.beginTransaction()
        try {
            db.delete("telemetry_history", null, null)
            items.forEach { item ->
                val values = ContentValues().apply {
                    put("id", item.id)
                    put("payload", gson.toJson(item))
                    put("created_at", System.currentTimeMillis())
                }
                db.insertWithOnConflict(
                    "telemetry_history",
                    null,
                    values,
                    android.database.sqlite.SQLiteDatabase.CONFLICT_REPLACE
                )
            }
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
    }

    fun getHistory(limit: Int = 50): List<VehicleHistory> {
        val result = mutableListOf<VehicleHistory>()
        helper.readableDatabase.query(
            "telemetry_history",
            arrayOf("payload"),
            null,
            null,
            null,
            null,
            "id DESC",
            limit.toString()
        ).use { cursor ->
            while (cursor.moveToNext()) {
                result.add(gson.fromJson(cursor.getString(0), VehicleHistory::class.java))
            }
        }
        return result
    }
}
