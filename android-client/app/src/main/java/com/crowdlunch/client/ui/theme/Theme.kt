package com.crowdlunch.client.ui.theme

import android.animation.ValueAnimator
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.crowdlunch.client.R

/**
 * The spectator display's palette, carried onto the phone so a Player can tell
 * at a glance that the two surfaces belong to the same Game Session.
 *
 * These are raw world colours. Everything a composable actually uses goes
 * through a Material colour role, so light and dark resolve from the scheme
 * instead of from these constants.
 */
object CrowdPalette {
    val Ground = Color(0xFF0B0F14)
    val Surface = Color(0xFF141B23)
    val SurfaceRaised = Color(0xFF1D2733)
    val Ink = Color(0xFFEEF4FA)
    val InkDim = Color(0xFFA8B8C6)
    val Green = Color(0xFF00FF88)
    val Cyan = Color(0xFF00CCFF)
    val Amber = Color(0xFFFFCC00)
    val Red = Color(0xFFFF4D5E)
}

/**
 * The Game Code is the one thing the room's display and the phone both show, so
 * it is rendered the same way on both: cyan pixel type on the dark ground, in
 * every theme. That plate is the reason the code is legible from across a desk
 * even when the phone itself is in light mode.
 */
object CodePlateColors {
    val Ground = CrowdPalette.Ground
    val Ink = CrowdPalette.Ink
    val Dim = CrowdPalette.InkDim
    val Code = CrowdPalette.Cyan
    val Outline = Color(0xFF253240)
}

val PixelFamily = FontFamily(
    Font(R.font.press_start_2p, FontWeight.Normal),
)

private val LightScheme = lightColorScheme(
    primary = Color(0xFF00694A),
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFF89F8C0),
    onPrimaryContainer = Color(0xFF00210F),
    inversePrimary = Color(0xFF00FF88),
    secondary = Color(0xFF00657F),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFB6EBFF),
    onSecondaryContainer = Color(0xFF001F2A),
    tertiary = Color(0xFF6F5300),
    onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = Color(0xFFFFE08A),
    onTertiaryContainer = Color(0xFF231A00),
    error = Color(0xFFB3261E),
    onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFFFDAD6),
    onErrorContainer = Color(0xFF410002),
    background = Color(0xFFF4F7F9),
    onBackground = Color(0xFF101820),
    surface = Color(0xFFF4F7F9),
    onSurface = Color(0xFF101820),
    surfaceVariant = Color(0xFFDCE3E9),
    onSurfaceVariant = Color(0xFF46565F),
    surfaceContainerLowest = Color(0xFFFFFFFF),
    surfaceContainerLow = Color(0xFFF9FBFC),
    surfaceContainer = Color(0xFFEEF2F5),
    surfaceContainerHigh = Color(0xFFE8EDF1),
    surfaceContainerHighest = Color(0xFFE2E8EC),
    outline = Color(0xFF6F7F89),
    outlineVariant = Color(0xFFC3CDD4),
    inverseSurface = Color(0xFF101820),
    inverseOnSurface = Color(0xFFF4F7F9),
    scrim = Color(0xFF000000),
)

private val DarkScheme = darkColorScheme(
    primary = CrowdPalette.Green,
    onPrimary = Color(0xFF00210F),
    primaryContainer = Color(0xFF00391D),
    onPrimaryContainer = Color(0xFF6BFFB2),
    inversePrimary = Color(0xFF00694A),
    secondary = CrowdPalette.Cyan,
    onSecondary = Color(0xFF001F2A),
    secondaryContainer = Color(0xFF004A5C),
    onSecondaryContainer = Color(0xFF9DE9FF),
    tertiary = CrowdPalette.Amber,
    onTertiary = Color(0xFF2A1F00),
    tertiaryContainer = Color(0xFF4A3A00),
    onTertiaryContainer = Color(0xFFFFE08A),
    error = CrowdPalette.Red,
    onError = Color(0xFF2A0006),
    errorContainer = Color(0xFF4A0E16),
    onErrorContainer = Color(0xFFFFB3BA),
    background = CrowdPalette.Ground,
    onBackground = CrowdPalette.Ink,
    surface = CrowdPalette.Ground,
    onSurface = CrowdPalette.Ink,
    surfaceVariant = CrowdPalette.SurfaceRaised,
    onSurfaceVariant = CrowdPalette.InkDim,
    surfaceContainerLowest = Color(0xFF070A0E),
    surfaceContainerLow = Color(0xFF101720),
    surfaceContainer = CrowdPalette.Surface,
    surfaceContainerHigh = Color(0xFF1A222C),
    surfaceContainerHighest = Color(0xFF212B37),
    outline = Color(0xFF3A4A5A),
    outlineVariant = Color(0xFF253240),
    inverseSurface = CrowdPalette.Ink,
    inverseOnSurface = Color(0xFF101720),
    scrim = Color(0xFF000000),
)

/**
 * Material's own type scale stays on the system face, so fields, buttons and
 * labels read as Android. The pixel face is opt-in through [PixelText] and is
 * only ever used for the game's voice: the Game Code, the Game State and Jump.
 */
private val CrowdTypography = Typography()

private val CrowdShapes = Shapes(
    extraSmall = androidx.compose.foundation.shape.RoundedCornerShape(6.dp),
    small = androidx.compose.foundation.shape.RoundedCornerShape(10.dp),
    medium = androidx.compose.foundation.shape.RoundedCornerShape(14.dp),
    large = androidx.compose.foundation.shape.RoundedCornerShape(20.dp),
    extraLarge = androidx.compose.foundation.shape.RoundedCornerShape(28.dp),
)

/** False when the system asks for animations to be removed. */
val LocalMotionEnabled = staticCompositionLocalOf { true }

@Composable
fun CrowdLunchTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    val motionEnabled = ValueAnimator.areAnimatorsEnabled()
    CompositionLocalProvider(LocalMotionEnabled provides motionEnabled) {
        MaterialTheme(
            colorScheme = if (darkTheme) DarkScheme else LightScheme,
            typography = CrowdTypography,
            shapes = CrowdShapes,
            content = content,
        )
    }
}

/** Pixel type sizes are deliberately few; short strings only. */
object PixelSizes {
    val Code = 26.sp
    val Jump = 56.sp
    val Countdown = 88.sp
    val SurfaceLabel = 20.sp
    val Label = 10.sp
    val Wordmark = 12.sp
}
