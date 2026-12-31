package com.wangzan101.mika.core.action

import com.wangzan101.mika.core.run.Attendance
import com.wangzan101.mika.core.run.RunOrigin
import com.wangzan101.mika.core.run.RunProvenance
import com.wangzan101.mika.core.safety.gate.ConfirmationRequest
import com.wangzan101.mika.core.safety.gate.IrrevAction
import org.junit.Assert.*
import org.junit.Test

class ApprovalPolicyTest {
    private val ask = ConfirmationRequest(IrrevAction.other, "target", "content", null, "app")

    @Test fun everyOriginAndAttendance() {
        for (origin in RunOrigin.entries) for (attendance in Attendance.entries) for (group in listOf(false, true)) for (level in ActionRisk.entries) {
            val run = RunProvenance(origin, attendance, group)
            val presentOwner = origin == RunOrigin.Ui && attendance != Attendance.Unattended && !group
            val expected = if (!level.outward) Approval.Allow else if (presentOwner) Approval.Ask else Approval.Deny
            assertEquals("$run $level", expected, ApprovalPolicy.decide(Risk(level), run))
            val gated = if (presentOwner) Approval.Ask else Approval.Deny
            assertEquals(gated, ApprovalPolicy.decide(Risk(level, payment = true), run))
            assertEquals(gated, ApprovalPolicy.decide(Risk(level, ask = ask), run))
        }
    }

    @Test fun externalAndIrreversibleApprovalsAreNeverTaskWide() {
        for (level in ActionRisk.entries.filter { it.outward }) {
            assertFalse(Risk(level, ask = ask).taskWide)
        }
        assertFalse(Risk(ActionRisk.Change, payment = true, ask = ask).taskWide)
        assertTrue(Risk(ActionRisk.Change, ask = ask).taskWide)
    }
}
