package com.microai.musicstudio.ui.sheets

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

data class StudioToolsState(
    val harmonicIntent: String = "uplifting",
    val emotionalArc: String = "hero_journey",
    val counterpointEnabled: Boolean = false,
    val vocalGuideEnabled: Boolean = false,
    val coverStyle: String = "none",
    val ambientMode: Boolean = false,
    val loopStingerMode: String = "full",
    val explainWhyMode: Boolean = false,
    val privacyMode: Boolean = true,
    val cloudOffload: Boolean = false,
    val activeProfile: String = "default",
    val lyricsText: String = "",
    val batteryPct: Int? = null,
    val isCharging: Boolean = false,
    val thermalStatus: String = "NOMINAL",
    val lastExplainText: String? = null,
    val abCompareSummary: String? = null,
    val midiDiffSummary: String? = null,
    val learningCurvePath: String? = null,
    val criticRounds: Int = 0,
)

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun StudioFeaturesSheet(
    tools: StudioToolsState,
    hasTrack: Boolean,
    hasPrevTrack: Boolean,
    onUpdateTools: (StudioToolsState) -> Unit,
    onShareMidi: () -> Unit,
    onCompareAB: () -> Unit,
    onDiffMidi: () -> Unit,
    onExportDashboardPng: () -> Unit,
    onScheduleBackgroundJob: () -> Unit,
    onExplainCurrent: () -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var lyricsInput by remember(tools.lyricsText) { mutableStateOf(tools.lyricsText) }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = StudioColors.Surface,
        contentColor = StudioColors.TextPrimary,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 6.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "STUDIO LAB & OS",
                color = StudioColors.TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.6.sp,
            )

            // ---- OS Status Card (Battery / Thermal / WorkManager / Share) ----
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text("DEVICE & OS GUARD", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    val batStr = tools.batteryPct?.let { "$it%${if (tools.isCharging) " ⚡" else ""}" } ?: "N/A"
                    Text("Battery: $batStr", color = StudioColors.TextPrimary, fontSize = 11.sp)
                    val thColor = when (tools.thermalStatus) {
                        "NOMINAL", "LIGHT" -> StudioColors.Success
                        "MODERATE" -> StudioColors.Warning
                        else -> StudioColors.Error
                    }
                    Text("Thermal: ${tools.thermalStatus}", color = thColor, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    SmallActionPill("Share MIDI", hasTrack, StudioColors.Secondary, Modifier.weight(1f), onShareMidi)
                    SmallActionPill("Queue Charging Job", true, StudioColors.Primary, Modifier.weight(1f), onScheduleBackgroundJob)
                }
            }

            // ---- #1 Harmonic Intent & #3 Emotional Arc ----
            ChipSelectSection(
                title = "#1 HARMONIC INTENT",
                options = listOf("uplifting", "nostalgic", "tense", "dreamy", "resolving"),
                selected = tools.harmonicIntent,
                accent = StudioColors.Primary,
            ) { onUpdateTools(tools.copy(harmonicIntent = it)) }

            ChipSelectSection(
                title = "#3 EMOTIONAL ARC",
                options = listOf("hero_journey", "rise", "fall", "wave", "flat"),
                selected = tools.emotionalArc,
                accent = StudioColors.Secondary,
            ) { onUpdateTools(tools.copy(emotionalArc = it)) }

            // ---- #14 Cover Style Transfer & #22 Loop / Stinger ----
            ChipSelectSection(
                title = "#14 COVER STYLE TRANSFER",
                options = listOf("none", "lofi", "jazz", "rock", "edm", "orchestral", "acoustic"),
                selected = tools.coverStyle,
                accent = StudioColors.Warning,
            ) { onUpdateTools(tools.copy(coverStyle = it)) }

            ChipSelectSection(
                title = "#22 FORMAT (FULL / LOOP / STINGER)",
                options = listOf("full", "loop", "stinger"),
                selected = tools.loopStingerMode,
                accent = StudioColors.Success,
            ) { onUpdateTools(tools.copy(loopStingerMode = it)) }

            // ---- #19 Multi-User Profiles ----
            ChipSelectSection(
                title = "#19 USER PROFILE",
                options = listOf("default", "producer", "student", "ambient_creator"),
                selected = tools.activeProfile,
                accent = StudioColors.TrackCounter,
            ) { onUpdateTools(tools.copy(activeProfile = it)) }

            // ---- #20 Lyrics-Aware Melody ----
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("#20 LYRICS-AWARE MELODY", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
                OutlinedTextField(
                    value = lyricsInput,
                    onValueChange = {
                        lyricsInput = it
                        onUpdateTools(tools.copy(lyricsText = it))
                    },
                    placeholder = { Text("Enter lyrics line for rhythmic melody...", color = StudioColors.TextMuted, fontSize = 11.sp) },
                    singleLine = true,
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = StudioColors.Primary,
                        unfocusedBorderColor = StudioColors.Border,
                        focusedTextColor = StudioColors.TextPrimary,
                        unfocusedTextColor = StudioColors.TextPrimary,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )
            }

            // ---- Toggles: #6, #11, #13, #23, #24, #25 ----
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .padding(horizontal = 12.dp, vertical = 6.dp),
            ) {
                FeatureToggleRow("#6 AI Counterpoint Module", tools.counterpointEnabled) {
                    onUpdateTools(tools.copy(counterpointEnabled = it))
                }
                FeatureToggleRow("#13 Vocal Guide Track", tools.vocalGuideEnabled) {
                    onUpdateTools(tools.copy(vocalGuideEnabled = it))
                }
                FeatureToggleRow("#23 Ambient Mode", tools.ambientMode) {
                    onUpdateTools(tools.copy(ambientMode = it))
                }
                FeatureToggleRow("#24 Explain-Why Mode", tools.explainWhyMode) {
                    onUpdateTools(tools.copy(explainWhyMode = it))
                }
                FeatureToggleRow("#25 Privacy Mode (Offline-only)", tools.privacyMode) {
                    onUpdateTools(tools.copy(privacyMode = it, cloudOffload = if (it) false else tools.cloudOffload))
                }
                FeatureToggleRow("#11 Cloud Offload (when online)", tools.cloudOffload) {
                    onUpdateTools(tools.copy(cloudOffload = it, privacyMode = if (it) false else tools.privacyMode))
                }
            }

            // ---- Tools Actions: #7 A/B Compare, #16 MIDI Diff, #18 PNG Dashboard, #24 Explain ----
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                SmallActionPill("#7 A/B Compare", hasPrevTrack && hasTrack, StudioColors.Primary, onClick = onCompareAB)
                SmallActionPill("#16 MIDI Diff", hasPrevTrack && hasTrack, StudioColors.Secondary, onClick = onDiffMidi)
                SmallActionPill("#18 Learning PNG", true, StudioColors.Success, onClick = onExportDashboardPng)
                SmallActionPill("#24 Explain", hasTrack, StudioColors.Warning, onClick = onExplainCurrent)
            }

            // ---- Dynamic outputs ----
            tools.abCompareSummary?.let { InfoBox("A/B COMPARE", it, StudioColors.Primary) }
            tools.midiDiffSummary?.let { InfoBox("MIDI DIFF", it, StudioColors.Secondary) }
            tools.lastExplainText?.let { InfoBox("EXPLAIN-WHY", it, StudioColors.Warning) }
            tools.learningCurvePath?.let { InfoBox("DASHBOARD PNG", "Saved: $it", StudioColors.Success) }

            Spacer(Modifier.height(16.dp))
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ChipSelectSection(
    title: String,
    options: List<String>,
    selected: String,
    accent: Color,
    onSelect: (String) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(title, color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            options.forEach { opt ->
                val isSel = opt == selected
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(14.dp))
                        .background(if (isSel) accent.copy(alpha = 0.22f) else StudioColors.SurfaceElevated)
                        .border(1.dp, if (isSel) accent else StudioColors.Border, RoundedCornerShape(14.dp))
                        .clickable { onSelect(opt) }
                        .padding(horizontal = 10.dp, vertical = 5.dp),
                ) {
                    Text(
                        text = opt,
                        color = if (isSel) accent else StudioColors.TextSecondary,
                        fontSize = 11.sp,
                        fontWeight = if (isSel) FontWeight.SemiBold else FontWeight.Normal,
                    )
                }
            }
        }
    }
}

@Composable
private fun FeatureToggleRow(
    label: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 2.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(label, color = StudioColors.TextPrimary, fontSize = 12.sp)
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            colors = SwitchDefaults.colors(
                checkedThumbColor = StudioColors.TextPrimary,
                checkedTrackColor = StudioColors.Primary,
                uncheckedThumbColor = StudioColors.TextSecondary,
                uncheckedTrackColor = StudioColors.Border,
            ),
        )
    }
}

@Composable
private fun SmallActionPill(
    label: String,
    enabled: Boolean,
    accent: Color,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(if (enabled) accent.copy(alpha = 0.14f) else StudioColors.SurfaceElevated)
            .border(1.dp, if (enabled) accent.copy(alpha = 0.65f) else StudioColors.Border, RoundedCornerShape(12.dp))
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 10.dp, vertical = 7.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            color = if (enabled) accent else StudioColors.TextMuted,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
private fun InfoBox(title: String, body: String, accent: Color) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(accent.copy(alpha = 0.08f))
            .border(1.dp, accent.copy(alpha = 0.35f), RoundedCornerShape(10.dp))
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(3.dp),
    ) {
        Text(title, color = accent, fontSize = 9.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
        Text(body, color = StudioColors.TextPrimary, fontSize = 11.sp)
    }
}
