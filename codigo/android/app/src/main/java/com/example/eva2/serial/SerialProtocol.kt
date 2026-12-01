package com.example.eva2.serial

import org.json.JSONObject
import java.util.zip.CRC32

object SerialProtocol {
    fun crc32(value: String): String {
        val crc = CRC32()
        crc.update(value.toByteArray(Charsets.UTF_8))
        return crc.value.toString(16).uppercase().padStart(8, '0')
    }

    fun command(id: String, cmd: String, value: Int = 0): String {
        val crc = crc32("$id|$cmd|$value")
        return JSONObject()
            .put("id", id)
            .put("cmd", cmd)
            .put("value", value)
            .put("crc", crc)
            .toString()
    }
}
