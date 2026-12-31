package com.wangzan101.mika.device.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.wangzan101.mika.R
import com.wangzan101.mika.settings.DeviceAccessSettings
import com.wangzan101.mika.ui.components.FooterNote

@Suppress("UNUSED_PARAMETER")
@Composable
fun DeviceAccessSection(settings: DeviceAccessSettings) {
    FooterNote(stringResource(R.string.mjarvis_locked_safety))
}
