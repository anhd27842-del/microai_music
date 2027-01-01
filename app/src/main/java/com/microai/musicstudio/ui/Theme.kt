package com.microai.musicstudio.ui

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * Dark Studio Pro color tokens (Material 3 Dark).
 */
object StudioColors {
    val Background = Color(0xFF0B0B0F)
    val Surface = Color(0xFF15151C)
    val SurfaceElevated = Color(0xFF1E1E28)
    val PianoRollBg = Color(0xFF0D0D10)
    val Border = Color(0xFF2D2D3A)
    val Divider = Color(0xFF1E1E28)

    val Primary = Color(0xFF8B5CF6)
    val PrimaryEnd = Color(0xFF6366F1)
    val Secondary = Color(0xFF22D3EE)

    val Success = Color(0xFF4ADE80)
    val Warning = Color(0xFFFBBF24)
    val Error = Color(0xFFF87171)

    val TextPrimary = Color(0xFFF1F5F9)
    val TextSecondary = Color(0xFF94A3B8)
    val TextMuted = Color(0xFF64748B)

    // Track colors for PianoRollCanvas
    val TrackMelody = Color(0xFF8B5CF6)
    val TrackVocalGuide = Color(0xFFEC4899)
    val TrackCounter = Color(0xFFA78BFA)
    val TrackComp = Color(0xFF6366F1)
    val TrackBass = Color(0xFF22D3EE)
    val TrackArp = Color(0xFF4ADE80)
    val TrackPad = Color(0xFF38BDF8)
    val TrackDrum = Color(0xFFFB923C)

    val PrimaryGradient = Brush.horizontalGradient(
        colors = listOf(Primary, PrimaryEnd)
    )

    val WaveformBgGradient = Brush.verticalGradient(
        colors = listOf(PianoRollBg, Surface)
    )

    val WaveformStrokeGradient = Brush.horizontalGradient(
        colors = listOf(Secondary, Primary, PrimaryEnd)
    )

    val ChipFocusedBorderGradient = Brush.horizontalGradient(
        colors = listOf(Primary, Secondary)
    )
}

private val StudioDarkColorScheme = darkColorScheme(
    primary = StudioColors.Primary,
    onPrimary = StudioColors.TextPrimary,
    secondary = StudioColors.Secondary,
    onSecondary = StudioColors.Background,
    tertiary = StudioColors.PrimaryEnd,
    background = StudioColors.Background,
    onBackground = StudioColors.TextPrimary,
    surface = StudioColors.Surface,
    onSurface = StudioColors.TextPrimary,
    surfaceVariant = StudioColors.SurfaceElevated,
    onSurfaceVariant = StudioColors.TextSecondary,
    outline = StudioColors.Border,
    error = StudioColors.Error,
    onError = StudioColors.Background,
)

private val StudioTypography = Typography(
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 15.sp,
        letterSpacing = 2.sp,
        color = StudioColors.TextPrimary,
    ),
    titleSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 13.sp,
        letterSpacing = 0.4.sp,
        color = StudioColors.TextPrimary,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 13.sp,
        color = StudioColors.TextPrimary,
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 11.sp,
        color = StudioColors.TextSecondary,
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        color = StudioColors.TextPrimary,
    ),
    labelSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 10.sp,
        color = StudioColors.TextSecondary,
    ),
)

private val StudioShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(18.dp),
    extraLarge = RoundedCornerShape(20.dp),
)

@Composable
fun MicroAiStudioTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = StudioDarkColorScheme,
        typography = StudioTypography,
        shapes = StudioShapes,
        content = content,
    )
}
