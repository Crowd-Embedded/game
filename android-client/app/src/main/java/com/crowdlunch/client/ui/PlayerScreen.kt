package com.crowdlunch.client.ui

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.crowdlunch.client.GamePhase
import com.crowdlunch.client.Link
import com.crowdlunch.client.PlayerStatus
import com.crowdlunch.client.PlayerUiState
import com.crowdlunch.client.PlayerViewModel
import com.crowdlunch.client.ProblemAction
import com.crowdlunch.client.ProblemKind
import com.crowdlunch.client.R
import com.crowdlunch.client.ui.theme.LocalMotionEnabled
import com.crowdlunch.client.ui.theme.PixelSizes

@Composable
fun PlayerApp(viewModel: PlayerViewModel = viewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val motion = LocalMotionEnabled.current

    KeepScreenOn(enabled = !state.onLanding)

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        AnimatedContent(
            targetState = state.onLanding,
            transitionSpec = {
                if (!motion) {
                    EnterTransition.None togetherWith ExitTransition.None
                } else {
                    (fadeIn(tween(220)) + scaleIn(initialScale = 0.99f, animationSpec = tween(220)))
                        .togetherWith(fadeOut(tween(140)))
                }
            },
            label = "screen",
        ) { landing ->
            if (landing) {
                LandingScreen(state, viewModel)
            } else {
                ControllerScreen(state, viewModel)
            }
        }
    }
}

/** A race is 60 seconds; a screen that sleeps mid-race loses the race. */
@Composable
private fun KeepScreenOn(enabled: Boolean) {
    val view = LocalView.current
    DisposableEffect(enabled) {
        view.keepScreenOn = enabled
        onDispose { view.keepScreenOn = false }
    }
}

// ---------------------------------------------------------------------------
// Landing
// ---------------------------------------------------------------------------

@Composable
private fun LandingScreen(state: PlayerUiState, viewModel: PlayerViewModel) {
    val context = LocalContext.current
    val focus = LocalFocusManager.current

    val permission = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        if (granted) viewModel.join() else viewModel.onPermissionDenied()
    }

    fun attemptJoin() {
        focus.clearFocus()
        if (Build.VERSION.SDK_INT >= 37 && !hasLocalNetwork(context)) {
            viewModel.onPermissionPending()
            permission.launch(Manifest.permission.ACCESS_LOCAL_NETWORK)
        } else {
            viewModel.join()
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
            .imePadding()
            .padding(horizontal = 24.dp),
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.Center,
        ) {
            Wordmark()
            Spacer(Modifier.height(10.dp))
            Text(
                text = stringResource(R.string.landing_tagline),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(36.dp))

            OutlinedTextField(
                value = state.name,
                onValueChange = viewModel::onNameChange,
                label = { Text(stringResource(R.string.field_name)) },
                placeholder = { Text(stringResource(R.string.field_name_placeholder)) },
                isError = state.problem?.kind in
                    setOf(ProblemKind.NAME_MISSING, ProblemKind.NAME_TAKEN),
                singleLine = true,
                shape = MaterialTheme.shapes.small,
                keyboardOptions = KeyboardOptions(
                    capitalization = KeyboardCapitalization.Words,
                    imeAction = ImeAction.Next,
                ),
                keyboardActions = KeyboardActions(onNext = { focus.moveFocus(FocusDirection.Down) }),
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(
                value = state.host,
                onValueChange = viewModel::onHostChange,
                label = { Text(stringResource(R.string.field_host)) },
                placeholder = { Text(stringResource(R.string.field_host_placeholder)) },
                isError = state.problem?.kind == ProblemKind.HOST_MISSING,
                singleLine = true,
                shape = MaterialTheme.shapes.small,
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Uri,
                    imeAction = ImeAction.Done,
                ),
                keyboardActions = KeyboardActions(onDone = { attemptJoin() }),
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = stringResource(R.string.field_host_support),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Spacer(Modifier.height(20.dp))
            AutojoinRow(checked = state.autoJoin, onChange = viewModel::onAutoJoinChange)

            Spacer(Modifier.height(24.dp))
            Button(
                onClick = { attemptJoin() },
                shape = MaterialTheme.shapes.medium,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(56.dp),
            ) {
                Text(
                    text = stringResource(R.string.join),
                    style = MaterialTheme.typography.titleMedium,
                )
            }

            val problem = state.problem
            if (problem != null) {
                Spacer(Modifier.height(20.dp))
                ProblemBlock(
                    problem = problem,
                    onAction = { action ->
                        when (action) {
                            ProblemAction.SETTINGS -> context.openAppSettings()
                            ProblemAction.RETRY -> attemptJoin()
                            ProblemAction.NONE -> Unit
                        }
                    },
                )
            } else if (state.banner != null) {
                Spacer(Modifier.height(20.dp))
                BannerLine(state.banner)
            }
        }
        Spacer(Modifier.height(20.dp))
    }
}

@Composable
private fun AutojoinRow(checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(MaterialTheme.shapes.small)
            .toggleable(
                value = checked,
                role = Role.Switch,
                onValueChange = onChange,
            )
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(
                text = stringResource(R.string.autojoin),
                style = MaterialTheme.typography.titleSmall,
            )
            Spacer(Modifier.height(2.dp))
            Text(
                text = stringResource(R.string.autojoin_support),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Spacer(Modifier.width(16.dp))
        Switch(checked = checked, onCheckedChange = null)
    }
}

// ---------------------------------------------------------------------------
// Controller
// ---------------------------------------------------------------------------

@Composable
private fun ControllerScreen(state: PlayerUiState, viewModel: PlayerViewModel) {
    val scheme = MaterialTheme.colorScheme
    BackHandler { viewModel.stop() }

    val count = state.playerCount
    val max = state.maxPlayers
    val countLabel = if (count != null && max != null) {
        stringResource(R.string.player_count, count, max)
    } else {
        null
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
            .padding(horizontal = 20.dp),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // While a race is over, the plate already says ENDED and the banner
            // explains the wait; a "Connecting" pill would only argue with them.
            if (state.link == Link.LIVE || state.phase != GamePhase.ENDED) {
                ConnectionPill(state.link)
            }
            Spacer(Modifier.weight(1f))
            TextButton(
                onClick = viewModel::stop,
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text(
                    text = stringResource(R.string.stop),
                    style = MaterialTheme.typography.labelLarge,
                    color = scheme.onSurfaceVariant,
                )
            }
        }

        Spacer(Modifier.height(4.dp))
        CodePlate(code = state.code, phase = state.phase, count = countLabel)

        // Reserved even when empty: a banner must never push the surface out
        // from under a thumb that is already pressing it.
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 26.dp)
                .padding(top = 8.dp),
            contentAlignment = Alignment.CenterStart,
        ) {
            BannerLine(state.banner)
        }

        Spacer(Modifier.height(6.dp))

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f),
        ) {
            val mode = state.surfaceMode()
            ActionSurface(
                enabled = state.canAct,
                paint = mode.paint(),
                onClick = viewModel::jump,
                modifier = Modifier
                    .fillMaxSize()
                    .laneSwipes(
                        enabled = state.canAct,
                        onSwipe = { direction ->
                            when (direction) {
                                SwipeDirection.LEFT -> viewModel.laneLeft()
                                SwipeDirection.RIGHT -> viewModel.laneRight()
                                SwipeDirection.UP -> viewModel.jump()
                                SwipeDirection.DOWN -> viewModel.useOnlyPowerup()
                            }
                        },
                    ),
            ) {
                SurfaceContent(state, countLabel, viewModel::playAgain)
            }
        }

        // Docked outside the jump surface: a thumb that misses a powerup lands on
        // dead space instead of jumping, and the rail sits where the thumb already is.
        if (state.canAct && state.powerups.isNotEmpty()) {
            Spacer(Modifier.height(10.dp))
            PowerupRail(
                counts = state.powerups,
                enabled = state.canAct,
                onUse = viewModel::usePowerup,
            )
        }

        Spacer(Modifier.height(10.dp))
    }
}

private enum class SurfaceMode { CONNECTING, WAITING, COUNTDOWN, PLAYING, FINISHED, ELIMINATED, ENDED }

private fun PlayerUiState.surfaceMode(): SurfaceMode = when {
    phase == null -> SurfaceMode.CONNECTING
    phase == GamePhase.ENDED -> SurfaceMode.ENDED
    me == PlayerStatus.FINISHED -> SurfaceMode.FINISHED
    me == PlayerStatus.ELIMINATED -> SurfaceMode.ELIMINATED
    phase == GamePhase.COUNTDOWN -> SurfaceMode.COUNTDOWN
    phase == GamePhase.PLAYING -> SurfaceMode.PLAYING
    else -> SurfaceMode.WAITING
}

/**
 * Live is a deep panel with a neon edge that floods with colour under the
 * thumb, not a slab of green: the phone sits in a hand for a full minute and
 * the press is the moment worth spending the light on.
 */
@Composable
private fun SurfaceMode.paint(): SurfacePaint {
    val scheme = MaterialTheme.colorScheme
    return when (this) {
        SurfaceMode.PLAYING -> SurfacePaint(
            container = scheme.primaryContainer,
            content = scheme.onPrimaryContainer,
            border = scheme.primary,
            pressedContainer = scheme.primary,
            pressedContent = scheme.onPrimary,
        )

        SurfaceMode.FINISHED -> SurfacePaint(
            container = scheme.primaryContainer,
            content = scheme.onPrimaryContainer,
            border = scheme.primary,
        )

        SurfaceMode.COUNTDOWN -> SurfacePaint(
            container = scheme.surfaceContainerHigh,
            content = scheme.onSurface,
            border = scheme.tertiary.copy(alpha = 0.55f),
        )

        SurfaceMode.ELIMINATED -> SurfacePaint(
            container = scheme.errorContainer,
            content = scheme.onErrorContainer,
        )

        SurfaceMode.WAITING, SurfaceMode.ENDED -> SurfacePaint(
            container = scheme.surfaceContainerHigh,
            content = scheme.onSurface,
        )

        SurfaceMode.CONNECTING -> SurfacePaint(
            container = scheme.surfaceContainer,
            content = scheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun SurfaceContent(
    state: PlayerUiState,
    countLabel: String?,
    onJoinNext: () -> Unit,
) {
    val scheme = MaterialTheme.colorScheme
    val ink = LocalContentColor.current
    when (state.surfaceMode()) {
        SurfaceMode.CONNECTING -> {
            PixelText(stringResource(R.string.surface_connecting), PixelSizes.SurfaceLabel, ink)
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.surface_connecting_body),
                style = MaterialTheme.typography.bodyLarge,
                textAlign = TextAlign.Center,
            )
        }

        SurfaceMode.WAITING -> {
            PixelText(stringResource(R.string.surface_waiting), PixelSizes.SurfaceLabel, ink)
            Spacer(Modifier.height(12.dp))
            Text(
                text = countLabel?.let { stringResource(R.string.surface_waiting_body_count, it) }
                    ?: stringResource(R.string.surface_waiting_body),
                style = MaterialTheme.typography.titleMedium,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = stringResource(R.string.surface_waiting_hint),
                style = MaterialTheme.typography.bodySmall,
                color = scheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }

        SurfaceMode.COUNTDOWN -> {
            PixelText(
                text = state.countdown.coerceAtLeast(0).toString(),
                fontSize = PixelSizes.Countdown,
                color = scheme.tertiary,
            )
            Spacer(Modifier.height(8.dp))
            PixelText(
                text = stringResource(R.string.surface_get_ready),
                fontSize = PixelSizes.SurfaceLabel,
                color = scheme.onSurfaceVariant,
            )
        }

        SurfaceMode.PLAYING -> {
            PixelText(
                text = stringResource(R.string.surface_jump),
                fontSize = PixelSizes.Jump,
                color = scheme.primary,
            )
            Spacer(Modifier.height(8.dp))
            Text(
                text = stringResource(R.string.surface_lane_hint),
                style = MaterialTheme.typography.bodySmall,
                textAlign = TextAlign.Center,
            )
        }

        SurfaceMode.FINISHED -> {
            PixelText(stringResource(R.string.surface_finished), PixelSizes.SurfaceLabel, scheme.primary)
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.surface_finished_body),
                style = MaterialTheme.typography.titleMedium,
                textAlign = TextAlign.Center,
            )
        }

        SurfaceMode.ELIMINATED -> {
            PixelText(stringResource(R.string.surface_eliminated), PixelSizes.SurfaceLabel, ink)
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.surface_eliminated_body),
                style = MaterialTheme.typography.bodyLarge,
                textAlign = TextAlign.Center,
            )
        }

        SurfaceMode.ENDED -> {
            PixelText(stringResource(R.string.surface_race_over), PixelSizes.SurfaceLabel, ink)
            Spacer(Modifier.height(12.dp))
            Text(
                text = state.winnerName?.let { stringResource(R.string.surface_winner, it) }
                    ?: stringResource(R.string.surface_no_winner),
                style = MaterialTheme.typography.titleMedium,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(16.dp))
            if (state.autoJoin) {
                Text(
                    text = if (state.nextRaceIn > 0) {
                        stringResource(R.string.surface_next_in, state.nextRaceIn)
                    } else {
                        stringResource(R.string.surface_next_starting)
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = scheme.onSurfaceVariant,
                )
                val total = state.playerCount ?: 0
                if (total > 0) {
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = stringResource(R.string.surface_ready, state.readyCount, total),
                        style = MaterialTheme.typography.bodySmall,
                        color = scheme.onSurfaceVariant,
                    )
                }
            } else if (state.readySent) {
                Text(
                    text = stringResource(R.string.surface_ready_confirmed),
                    style = MaterialTheme.typography.titleSmall,
                    textAlign = TextAlign.Center,
                )
                if (state.nextRaceIn > 0) {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = stringResource(R.string.surface_next_in, state.nextRaceIn),
                        style = MaterialTheme.typography.bodySmall,
                        color = scheme.onSurfaceVariant,
                    )
                }
            } else {
                Button(onClick = onJoinNext) {
                    Text(
                        text = stringResource(R.string.surface_race_again),
                        style = MaterialTheme.typography.titleSmall,
                    )
                }
                Spacer(Modifier.height(8.dp))
                Text(
                    text = if (state.nextRaceIn > 0) {
                        stringResource(R.string.surface_race_again_hint, state.nextRaceIn)
                    } else {
                        stringResource(R.string.surface_race_again_released)
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = scheme.onSurfaceVariant,
                )
            }
        }
    }
}

// ---------------------------------------------------------------------------

private fun hasLocalNetwork(context: Context): Boolean =
    context.checkSelfPermission(Manifest.permission.ACCESS_LOCAL_NETWORK) ==
        PackageManager.PERMISSION_GRANTED

private fun Context.openAppSettings() {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.fromParts("package", packageName, null),
    ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    startActivity(intent)
}
