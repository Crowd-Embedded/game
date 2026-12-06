package com.crowdlunch.client.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import com.crowdlunch.client.Banner
import com.crowdlunch.client.GamePhase
import com.crowdlunch.client.Link
import com.crowdlunch.client.Problem
import com.crowdlunch.client.ProblemAction
import com.crowdlunch.client.ProblemKind
import com.crowdlunch.client.R
import com.crowdlunch.client.ui.theme.CodePlateColors
import com.crowdlunch.client.ui.theme.CrowdPalette
import com.crowdlunch.client.ui.theme.LocalMotionEnabled
import com.crowdlunch.client.ui.theme.PixelFamily
import com.crowdlunch.client.ui.theme.PixelSizes
import kotlin.math.abs

/**
 * The game's voice. Short strings only: Press Start 2P has one weight, one
 * width and no lowercase, so it cannot carry a sentence.
 */
@Composable
fun PixelText(
    text: String,
    fontSize: TextUnit,
    color: Color,
    modifier: Modifier = Modifier,
    letterSpacing: TextUnit = 0.12.em,
) {
    Text(
        text = text,
        modifier = modifier,
        color = color,
        maxLines = 1,
        softWrap = false,
        overflow = TextOverflow.Clip,
        style = TextStyle(
            fontFamily = PixelFamily,
            fontSize = fontSize,
            lineHeight = fontSize * 1.35f,
            letterSpacing = letterSpacing,
        ),
    )
}

@Composable
fun Wordmark(modifier: Modifier = Modifier) {
    PixelText(
        text = stringResource(R.string.app_name).uppercase(),
        fontSize = PixelSizes.Wordmark,
        color = MaterialTheme.colorScheme.onSurface,
        modifier = modifier,
        letterSpacing = 0.06.em,
    )
}

/**
 * A dot plus a word. The word is there because a colour alone is not a status,
 * and because the socket can drop while the screen still looks calm.
 */
@Composable
fun ConnectionPill(link: Link, modifier: Modifier = Modifier) {
    val scheme = MaterialTheme.colorScheme
    val (dot, label) = when (link) {
        Link.LIVE -> scheme.primary to stringResource(R.string.hud_connected)
        Link.LOST -> scheme.error to stringResource(R.string.hud_lost)
        Link.CONNECTING -> scheme.tertiary to stringResource(R.string.hud_connecting)
        Link.IDLE, Link.OFFLINE -> return
    }
    Row(modifier = modifier, verticalAlignment = Alignment.CenterVertically) {
        Box(
            Modifier
                .size(8.dp)
                .clip(CircleShape)
                .background(dot),
        )
        Spacer(Modifier.width(8.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = scheme.onSurfaceVariant,
            maxLines = 1,
        )
    }
}

/**
 * The Game Code is the one object the room's display and the phone share, so it
 * is drawn the same way on both: cyan pixel type on the dark ground. The plate
 * keeps that identity in light mode, and its height never changes, so the Jump
 * surface below it cannot move under a thumb that is already pressing.
 */
@Composable
fun CodePlate(
    code: String?,
    phase: GamePhase?,
    count: String?,
    modifier: Modifier = Modifier,
) {
    val shape = MaterialTheme.shapes.medium
    Row(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = 78.dp)
            .clip(shape)
            .background(CodePlateColors.Ground)
            .border(1.dp, CodePlateColors.Outline, shape)
            .padding(horizontal = 18.dp, vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column {
            Text(
                text = stringResource(R.string.game_code_label).uppercase(),
                style = MaterialTheme.typography.labelSmall,
                color = CodePlateColors.Dim,
                maxLines = 1,
                letterSpacing = 0.14.em,
            )
            Spacer(Modifier.height(4.dp))
            PixelText(
                text = code ?: stringResource(R.string.game_code_unknown),
                fontSize = PixelSizes.Code,
                color = if (code == null) CodePlateColors.Dim else CodePlateColors.Code,
                letterSpacing = 0.18.em,
            )
        }
        Spacer(Modifier.weight(1f))
        Column(horizontalAlignment = Alignment.End) {
            PixelText(
                text = phaseWord(phase),
                fontSize = PixelSizes.Label,
                color = phaseColor(phase),
                letterSpacing = 0.1.em,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = count.orEmpty(),
                style = MaterialTheme.typography.labelSmall,
                color = CodePlateColors.Dim,
                maxLines = 1,
            )
        }
    }
}

@Composable
private fun phaseWord(phase: GamePhase?): String = when (phase) {
    null -> stringResource(R.string.phase_connecting)
    GamePhase.WAITING -> stringResource(R.string.phase_waiting)
    GamePhase.COUNTDOWN -> stringResource(R.string.phase_countdown)
    GamePhase.PLAYING -> stringResource(R.string.phase_playing)
    GamePhase.ENDED -> stringResource(R.string.phase_ended)
}

private fun phaseColor(phase: GamePhase?): Color = when (phase) {
    GamePhase.PLAYING -> CrowdPalette.Green
    GamePhase.WAITING, GamePhase.COUNTDOWN -> CrowdPalette.Amber
    GamePhase.ENDED -> CodePlateColors.Ink
    null -> CodePlateColors.Dim
}

/**
 * How the action surface is painted. The container answers "can I act", and the
 * pressed pair makes the whole panel light up under the thumb.
 */
data class SurfacePaint(
    val container: Color,
    val content: Color,
    val border: Color? = null,
    val pressedContainer: Color = container,
    val pressedContent: Color = content,
)

/**
 * The whole screen while a race is live. Its fill answers "can I act right now"
 * and its contents answer "what is happening", so nothing else has to compete
 * for the thumb.
 */
@Composable
fun ActionSurface(
    enabled: Boolean,
    paint: SurfacePaint,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    val motion = LocalMotionEnabled.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val active = pressed && enabled
    val haptics = LocalHapticFeedback.current
    val shape = MaterialTheme.shapes.extraLarge

    val scale by animateFloatAsState(
        targetValue = if (active) 0.982f else 1f,
        animationSpec = if (motion) spring(dampingRatio = 0.62f, stiffness = 900f) else snap(),
        label = "press",
    )
    val fill by animateColorAsState(
        targetValue = if (active) paint.pressedContainer else paint.container,
        animationSpec = if (motion) spring(dampingRatio = 0.8f, stiffness = 1400f) else snap(),
        label = "fill",
    )
    val ink by animateColorAsState(
        targetValue = if (active) paint.pressedContent else paint.content,
        animationSpec = if (motion) tween(240) else snap(),
        label = "ink",
    )

    LaunchedEffect(pressed) {
        if (pressed && enabled) haptics.performHapticFeedback(HapticFeedbackType.LongPress)
    }

    Box(
        modifier = modifier
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .clip(shape)
            .background(fill)
            .then(
                if (paint.border != null) Modifier.border(1.5.dp, paint.border, shape) else Modifier,
            )
            .clickable(
                interactionSource = interaction,
                indication = LocalIndication.current,
                enabled = enabled,
                role = Role.Button,
                onClick = onClick,
            ),
        contentAlignment = Alignment.Center,
    ) {
        CompositionLocalProvider(LocalContentColor provides ink) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
                modifier = Modifier.padding(horizontal = 24.dp, vertical = 20.dp),
            ) {
                content()
            }
        }
    }
}

/**
 * A carried powerup type's presentation, and the action name the server expects.
 * [label] is a string resource; the count is appended by the rail.
 */
data class PowerupStyle(
    val label: Int,
    val container: Color,
    val content: Color,
)

/** The order the rail lays types out in, so a button does not move under a thumb. */
val POWERUP_ORDER = listOf("boost")

/**
 * The one table a new powerup type has to be added to, beside its name in the
 * server's `POWERUP_TYPES`. The rail needs no layout work: N carried types share
 * the width.
 */
@Composable
fun powerupStyles(): Map<String, PowerupStyle> {
    val scheme = MaterialTheme.colorScheme
    return mapOf(
        "boost" to PowerupStyle(
            label = R.string.boost,
            container = scheme.secondaryContainer,
            content = scheme.onSecondaryContainer,
        ),
    )
}

/**
 * The rail of powerups a Player is carrying, docked under the action surface rather
 * than inside it: a thumb that misses a button lands on dead space instead of
 * jumping, and the rail sits in the mirror position to the Jump surface rather than
 * the far corner of the screen.
 *
 * Nothing is drawn while nothing is carried, so the surface stays one action.
 */
@Composable
fun PowerupRail(
    counts: Map<String, Int>,
    enabled: Boolean,
    onUse: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    if (counts.isEmpty()) return
    val styles = powerupStyles()
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        POWERUP_ORDER.forEach { type ->
            val count = counts[type] ?: 0
            val style = styles[type]
            if (count <= 0 || style == null) return@forEach
            Surface(
                onClick = { onUse(type) },
                enabled = enabled,
                modifier = Modifier
                    .weight(1f)
                    .heightIn(min = 56.dp),
                shape = MaterialTheme.shapes.medium,
                color = style.container,
                contentColor = style.content,
            ) {
                Box(contentAlignment = Alignment.Center) {
                    PixelText(
                        text = if (count > 1) {
                            stringResource(
                                R.string.powerup_count,
                                stringResource(style.label),
                                count,
                            )
                        } else {
                            stringResource(style.label)
                        },
                        fontSize = 11.sp,
                        color = style.content,
                        letterSpacing = 0.1.em,
                    )
                }
            }
        }
    }
}

@Composable
fun BannerLine(banner: Banner?, modifier: Modifier = Modifier) {
    val text = when (banner) {
        null -> return
        Banner.FindingCode -> stringResource(R.string.banner_finding_code)
        is Banner.Joining -> stringResource(R.string.banner_joining, banner.code)
        Banner.WaitingForNext -> stringResource(R.string.banner_waiting_next)
        Banner.Reconnecting -> stringResource(R.string.banner_reconnecting)
        Banner.AwaitingPermission -> stringResource(R.string.banner_awaiting_permission)
    }
    val scheme = MaterialTheme.colorScheme
    Row(modifier = modifier, verticalAlignment = Alignment.CenterVertically) {
        Box(
            Modifier
                .size(6.dp)
                .clip(CircleShape)
                .background(scheme.onSurfaceVariant),
        )
        Spacer(Modifier.width(8.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.labelMedium,
            color = scheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

/**
 * Problems name the situation and the way out. They sit in the flow of the
 * screen rather than in a dialog, because none of them need an interruption.
 */
@Composable
fun ProblemBlock(
    problem: Problem,
    onAction: (ProblemAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    val scheme = MaterialTheme.colorScheme
    val title = when (problem.kind) {
        ProblemKind.NAME_MISSING -> stringResource(R.string.problem_name_title)
        ProblemKind.HOST_MISSING -> stringResource(R.string.problem_host_title)
        ProblemKind.UNREACHABLE -> stringResource(
            R.string.problem_unreachable_title,
            problem.host.orEmpty(),
        )
        ProblemKind.PERMISSION -> stringResource(R.string.problem_permission_title)
        ProblemKind.FULL -> stringResource(R.string.problem_full_title)
        ProblemKind.IN_PROGRESS -> stringResource(R.string.problem_in_progress_title)
        ProblemKind.EXPIRED -> stringResource(R.string.problem_expired_title)
        ProblemKind.NAME_TAKEN -> stringResource(R.string.problem_name_taken_title)
        ProblemKind.REFUSED -> stringResource(R.string.problem_refused_title)
    }
    val detail = when (problem.kind) {
        ProblemKind.NAME_MISSING -> stringResource(R.string.problem_name_detail)
        ProblemKind.HOST_MISSING -> stringResource(R.string.problem_host_detail)
        ProblemKind.UNREACHABLE -> stringResource(R.string.problem_unreachable_detail)
        ProblemKind.PERMISSION -> stringResource(R.string.problem_permission_detail)
        ProblemKind.FULL -> stringResource(R.string.problem_full_detail)
        ProblemKind.IN_PROGRESS -> stringResource(R.string.problem_in_progress_detail)
        ProblemKind.EXPIRED -> stringResource(R.string.problem_expired_detail)
        ProblemKind.NAME_TAKEN -> stringResource(R.string.problem_name_taken_detail)
        ProblemKind.REFUSED -> stringResource(
            R.string.problem_refused_detail,
            problem.detail.orEmpty(),
        )
    }

    Column(modifier = modifier) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier
                    .size(8.dp)
                    .clip(CircleShape)
                    .background(scheme.error),
            )
            Spacer(Modifier.width(8.dp))
            Text(
                text = title,
                style = MaterialTheme.typography.titleSmall,
                color = scheme.error,
            )
        }
        Spacer(Modifier.height(4.dp))
        Text(
            text = detail,
            style = MaterialTheme.typography.bodySmall,
            color = scheme.onSurfaceVariant,
        )
        if (problem.action != ProblemAction.NONE) {
            Spacer(Modifier.height(4.dp))
            TextButton(
                onClick = { onAction(problem.action) },
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text(
                    text = when (problem.action) {
                        ProblemAction.SETTINGS -> stringResource(R.string.problem_settings)
                        else -> stringResource(R.string.problem_retry)
                    },
                    style = MaterialTheme.typography.labelLarge,
                )
            }
        }
    }
}

/** Which way a thumb travelled across the action surface. */
enum class SwipeDirection { UP, DOWN, LEFT, RIGHT }

/**
 * Swipe control for the action surface: one Lane Change per left or right swipe, one
 * Jump per upward swipe. A swipe only counts once it covers [threshold] and dominates
 * the other axis two to one, so a thumb resting on the panel never steers the racer by
 * accident — the Player steers by feel, without looking at the phone.
 *
 * Tapping still jumps (the surface keeps its own click handler); this only adds the
 * gestures beside it.
 */
fun Modifier.laneSwipes(
    enabled: Boolean,
    onSwipe: (SwipeDirection) -> Unit,
    threshold: Dp = 48.dp,
): Modifier =
    pointerInput(enabled, threshold) {
        if (!enabled) return@pointerInput
        val minPx = threshold.toPx()
        var drag = Offset.Zero
        var fired = false
        detectDragGestures(
            onDragStart = {
                drag = Offset.Zero
                fired = false
            },
            onDragEnd = { fired = false },
            onDragCancel = { fired = false },
        ) { change, amount ->
            if (fired) return@detectDragGestures
            drag += amount
            change.consume()
            if (drag.getDistance() < minPx) return@detectDragGestures
            // One Lane per swipe: the first direction that dominates wins, and the
            // rest of this gesture is ignored so a long drag cannot cross two Lanes.
            val horizontal = abs(drag.x) >= abs(drag.y) * 2
            val vertical = abs(drag.y) >= abs(drag.x) * 2
            val direction = when {
                horizontal && drag.x < 0 -> SwipeDirection.LEFT
                horizontal && drag.x > 0 -> SwipeDirection.RIGHT
                vertical && drag.y < 0 -> SwipeDirection.UP
                vertical && drag.y > 0 -> SwipeDirection.DOWN
                else -> null
            }
            if (direction != null) {
                fired = true
                onSwipe(direction)
            }
        }
    }
