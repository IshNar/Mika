package com.wangzan101.mika.settings

import com.wangzan101.mika.core.workspace.AtomicFiles
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.File

/** mJarvis does not inherit old autonomous preferences or persistent grants. */
class ApprovalStore(private val file: File) {
    private val _autonomous = MutableStateFlow(false)
    val autonomous: StateFlow<Boolean> = _autonomous.asStateFlow()

    @Suppress("UNUSED_PARAMETER")
    @Synchronized fun setAutonomous(on: Boolean) {
        _autonomous.value = false
        file.parentFile?.mkdirs()
        AtomicFiles.write(file, """{"autonomous":false}""", durable = false)
    }
}
