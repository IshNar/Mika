package com.wangzan101.mika.settings

import com.wangzan101.mika.core.device.CredentialKind
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import javax.crypto.KeyGenerator

class DeviceAccessSettingsTest {
    @get:Rule val tmp = TemporaryFolder()
    private val key = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
    private fun settings() = DeviceAccessSettings(tmp.root, AesGcmKeyCipher { key })

    @Test fun noUnlockCredentialCanBeStored() {
        val s = settings()
        assertFalse(s.enabled)
        assertFalse(s.localEnabled)
        assertFalse(s.config.value.virtualDisplayWhileLocked)
        assertFalse(s.credentialConfigured)
        assertNull(s.credential())
        assertFalse(s.beginLocalAttempt())
        assertThrows(SecurityException::class.java) { s.setCredential(CredentialKind.Pin, "123456") }
        assertFalse(tmp.root.resolve("device-access.bin").exists())
    }

    @Test fun oldCredentialIsDiscardedAndOptInFailsClosed() {
        tmp.root.resolve("device-access.bin").writeText("old encrypted settings")
        val s = settings()
        assertFalse(tmp.root.resolve("device-access.bin").exists())
        assertThrows(IllegalArgumentException::class.java) { s.setEnabled(true) }
        assertThrows(IllegalArgumentException::class.java) { s.setVirtualDisplayWhileLocked(true) }
        assertFalse(settings().enabled)
        assertNull(settings().credential())
    }
}
