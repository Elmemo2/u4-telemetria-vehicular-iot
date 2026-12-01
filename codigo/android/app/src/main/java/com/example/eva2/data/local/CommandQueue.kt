package com.example.eva2.data.local

import android.content.ContentValues
import com.example.eva2.data.model.CommandRequest
import com.google.gson.Gson

class CommandQueue(
    private val helper: AppDatabaseHelper
) {
    private val gson = Gson()

    data class QueuedCommand(
        val id: Long,
        val request: CommandRequest
    )

    fun enqueue(request: CommandRequest) {
        val values = ContentValues().apply {
            put("payload", gson.toJson(request))
            put("created_at", System.currentTimeMillis())
        }
        helper.writableDatabase.insert("pending_commands", null, values)
    }

    fun pending(): List<QueuedCommand> {
        val result = mutableListOf<QueuedCommand>()
        helper.readableDatabase.query(
            "pending_commands",
            arrayOf("id", "payload"),
            null,
            null,
            null,
            null,
            "created_at ASC"
        ).use { cursor ->
            while (cursor.moveToNext()) {
                result.add(
                    QueuedCommand(
                        id = cursor.getLong(0),
                        request = gson.fromJson(cursor.getString(1), CommandRequest::class.java)
                    )
                )
            }
        }
        return result
    }

    fun remove(id: Long) {
        helper.writableDatabase.delete("pending_commands", "id = ?", arrayOf(id.toString()))
    }

    fun size(): Int {
        helper.readableDatabase.rawQuery("SELECT COUNT(*) FROM pending_commands", null).use {
            return if (it.moveToFirst()) it.getInt(0) else 0
        }
    }
}
