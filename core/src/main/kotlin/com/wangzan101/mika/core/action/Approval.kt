package com.wangzan101.mika.core.action

import com.wangzan101.mika.core.safety.gate.ConfirmationRequest
import com.wangzan101.mika.core.run.Attendance
import com.wangzan101.mika.core.run.RunOrigin
import com.wangzan101.mika.core.run.RunProvenance

/**
 * 一个动作的风险等级(记进审批记录,核查据此知道任务做过对外的事)。[Read] 只看或只在界面间移动;[Change] 在界面上改东西(点、打字);
 * [External] 把东西交给别人(发送、提交);[Irreversible] 做了收不回(付款、下单、删除);[Unknown] 看不清点的是什么。
 */
enum class ActionRisk { Read, Change, External, Irreversible, Unknown;

    /** 会影响屏幕之外的世界(或拿不准会不会)。 */
    val outward: Boolean get() = this == External || this == Irreversible || this == Unknown
}

/**
 * [payment] 为 true 时这一步真要花钱(付款、下单,或屏上有应付金额时的确认):询问时先问用户。
 * [ask] 不为空时是不在屏上、工具按这次的参数声明要问的一步(拨号、重置清空),询问时也先问用户,
 * 给用户看的就是它;同意只放行一字不差的这一步。
 */
data class Risk(val level: ActionRisk, val payment: Boolean = false, val ask: ConfirmationRequest? = null) {
    /**
     * 这类确认能不能「这次任务内同类都允许」:工具声明要问的([ask])、不花钱的一步都能(如拨号);
     * 只有花钱的照旧每次都问。放行按同类(动作、App、对象)分,换对象照旧问。
     */
    val taskWide: Boolean get() = ask != null && !payment && !level.outward
}

/**
 * 用户在确认卡片上的选择:同意这一次,这次任务内同类都同意([Task],花钱的确认不给,见 [Risk.taskWide];
 * 同类见 [com.wangzan101.mika.core.safety.gate.ConfirmationGate.sameKind]),或不同意。
 */
enum class ConfirmChoice { Once, Task, Deny;

    val approved: Boolean get() = this != Deny
}

/** 询问 / 自主:此刻是不是自主模式(中途换成自主时,正在跑的任务从下一步起照它)。由设置提供,测试里换成固定值。 */
fun interface ApprovalSettings {
    /** 自主模式:连付款也不先问。 */
    fun autonomous(): Boolean

    companion object {
        /** 询问(默认):付款和工具声明要问的那几步(拨号、重置清空,见 [Risk.ask])先问。 */
        val ASK = ApprovalSettings { false }
    }
}

sealed interface Approval {
    /** 不用问。 */
    data object Allow : Approval
    /** 要用户这一次的同意(有一次性同意就核对并用掉它)。 */
    data object Ask : Approval
    /** 本次运行不能向用户要同意，动作必须停下。 */
    data object Deny : Approval
}

/** mJarvis action policy: ordinary reads/changes stay automatic; sensitive actions need a foreground owner. */
object ApprovalPolicy {
    fun decide(risk: Risk, run: RunProvenance = RunProvenance()): Approval = when {
        // Payment is never approved remotely or in an unattended session.
        risk.payment -> if (run.ownerTask && run.origin == RunOrigin.Ui && run.attendance != Attendance.Unattended) Approval.Ask else Approval.Deny
        // External, irreversible and unknown actions must not run without a foreground owner.
        risk.ask != null || risk.level.outward ->
            if (run.ownerTask && run.origin == RunOrigin.Ui && run.attendance != Attendance.Unattended) Approval.Ask else Approval.Deny
        // Read and ordinary local changes preserve the original low-friction workflow.
        else -> Approval.Allow
    }
}
