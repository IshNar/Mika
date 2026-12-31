package com.wangzan101.mika.settings

import com.wangzan101.mika.core.device.CredentialKind
import com.wangzan101.mika.core.device.DeviceAccessStore
import com.wangzan101.mika.core.device.DeviceCredential
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.File

/** mJarvis never stores a device unlock credential or automates a locked device. */
data class DeviceAccessConfig(
    val enabled: Boolean = false,
    val virtualDisplayWhileLocked: Boolean = false,
    val kind: CredentialKind? = null,
    val blocked: Boolean = false,
    val localBlocked: Boolean = false,
    val revision: String = "",
)

@Suppress("UNUSED_PARAMETER")
class DeviceAccessSettings(private val dir: File, cipher: KeyCipher) : DeviceAccessStore {
    private val file = File(dir, "device-access.bin")
    val config = MutableStateFlow(DeviceAccessConfig()).asStateFlow()
    init { clearCredential() }
    override val enabled get() = false
    override val localEnabled get() = false
    override val credentialConfigured get() = false
    override val attemptBlocked get() = true
    @Synchronized fun setEnabled(on: Boolean) { require(!on) { "Unlock the phone yourself." } }
    @Synchronized fun setVirtualDisplayWhileLocked(on: Boolean) { require(!on) { "Unlock the phone yourself." } }
    @Synchronized fun setCredential(kind: CredentialKind, value: String) { throw SecurityException("Device credentials are not stored by mJarvis.") }
    @Synchronized fun clearCredential() { file.delete(); File(dir, "device-access.bin.tmp").delete() }
    override fun credential(): DeviceCredential? = null
    override fun beginAttempt(credential: DeviceCredential): Boolean = false
    override fun releaseAttempt(local: Boolean) = Unit
    override fun beginLocalAttempt(): Boolean = false
    override fun completeAttempt(credential: DeviceCredential) = Unit
}
