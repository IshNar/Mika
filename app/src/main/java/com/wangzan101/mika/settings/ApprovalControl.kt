package com.wangzan101.mika.settings

import com.wangzan101.mika.core.action.ApprovalSettings
import com.wangzan101.mika.core.safety.gate.ConfirmationGate

/** Every mJarvis run has the same mandatory approval boundary. */
@Suppress("UNUSED_PARAMETER")
class RunApproval(startAutonomous: Boolean) : ApprovalSettings {
    val startedAutonomous: Boolean = false
    override fun autonomous(): Boolean = false
    fun set(autonomous: Boolean) = Unit
    fun gate(): ConfirmationGate = ConfirmationGate()
}

@Suppress("UNUSED_PARAMETER")
class ApprovalControl(private val store: ApprovalStore) {
    @Synchronized fun start(alwaysAsk: Boolean = false): RunApproval = RunApproval(false)
    @Synchronized fun end(run: RunApproval) = Unit
    @Synchronized fun setAutonomous(on: Boolean) = store.setAutonomous(false)
}
