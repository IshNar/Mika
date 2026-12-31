package com.wangzan101.mika.cap.phone.shell.adb

import org.junit.Assert.assertEquals
import org.junit.Test

class AdbPairingNameTest {
    private val appId = "com.ishnar.mjarvis"

    @Test
    fun defaultPackageKeepsOriginalName() {
        assertEquals("mJarvis@Pixel 8", adbPairingName(appId, "Pixel 8"))
        assertEquals("mJarvis@", adbPairingName(appId, ""))
    }

    @Test
    fun sideBySideInstallsIncludeThePackageSuffix() {
        assertEquals("mJarvis-dev@Pixel 8", adbPairingName("$appId.dev", "Pixel 8"))
        assertEquals("mJarvis-logs@Pixel 8", adbPairingName("$appId.logs", "Pixel 8"))
        assertEquals("mJarvis-qa.beta@Pixel 8", adbPairingName("$appId.qa.beta", "Pixel 8"))
        assertEquals("mJarvis-dev@", adbPairingName("$appId.dev", ""))
    }
}
