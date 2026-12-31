package com.wangzan101.mika.settings

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class ApprovalStoreTest {
    @get:Rule val tmp = TemporaryFolder()

    @Test fun defaultAndImportedAutonomyStayOff() {
        val f = tmp.root.resolve("a.json")
        assertFalse(ApprovalStore(f).autonomous.value)
        f.writeText("""{"autonomous":true}""")
        val store = ApprovalStore(f)
        assertFalse(store.autonomous.value)
        store.setAutonomous(true)
        assertFalse(ApprovalStore(f).autonomous.value)
        assertTrue(f.readText().contains("false"))
    }

    @Test fun allRunsKeepApprovalBoundary() {
        val c = ApprovalControl(ApprovalStore(tmp.root.resolve("a.json")))
        val run = c.start()
        c.setAutonomous(true)
        assertFalse(run.startedAutonomous)
        assertFalse(run.autonomous())
        assertNotNull(run.gate())
        assertFalse(c.start(alwaysAsk = true).startedAutonomous)
        assertFalse(RunApproval(true).autonomous())
    }
}
