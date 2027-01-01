package com.microai.musicstudio.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

/**
 * Compact 36dp dark FilterChip with gradient border when expanded/focused.
 */
@Composable
fun StudioFilterChip(
    label: String,
    selected: String,
    options: List<String>,
    modifier: Modifier = Modifier,
    onSelect: (String) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(18.dp)
    val borderBrush = if (expanded) {
        StudioColors.ChipFocusedBorderGradient
    } else {
        SolidColor(StudioColors.Border)
    }

    Box(modifier = modifier) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(36.dp)
                .clip(shape)
                .background(StudioColors.SurfaceElevated)
                .border(width = 1.dp, brush = borderBrush, shape = shape)
                .clickable { expanded = true }
                .padding(horizontal = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = "$label: $selected",
                color = StudioColors.TextPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Spacer(Modifier.width(4.dp))
            ChevronDownMiniIcon(
                color = if (expanded) StudioColors.Secondary else StudioColors.TextSecondary,
                size = 11.dp,
            )
        }

        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false },
            modifier = Modifier
                .background(StudioColors.SurfaceElevated)
                .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp)),
        ) {
            options.forEach { opt ->
                val isCurrent = opt == selected
                DropdownMenuItem(
                    text = {
                        Text(
                            text = opt,
                            color = if (isCurrent) StudioColors.Primary else StudioColors.TextPrimary,
                            fontWeight = if (isCurrent) FontWeight.SemiBold else FontWeight.Normal,
                            fontSize = 12.sp,
                        )
                    },
                    modifier = if (isCurrent) {
                        Modifier.background(StudioColors.Primary.copy(alpha = 0.14f))
                    } else {
                        Modifier
                    },
                    onClick = {
                        onSelect(opt)
                        expanded = false
                    },
                )
            }
        }
    }
}

@Composable
fun ParamChipsGrid(
    mood: String,
    moods: List<String>,
    onMoodChange: (String) -> Unit,
    key: String,
    keys: List<String>,
    onKeyChange: (String) -> Unit,
    bpm: Int,
    bpms: List<String>,
    onBpmChange: (Int) -> Unit,
    instrument: String,
    instruments: List<String>,
    onInstrumentChange: (String) -> Unit,
    groove: String,
    grooves: List<String>,
    onGrooveChange: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            StudioFilterChip("Cảm xúc", mood, moods, Modifier.weight(1.30f), onMoodChange)
            StudioFilterChip("Tông", key, keys, Modifier.weight(0.75f), onKeyChange)
            StudioFilterChip("BPM", bpm.toString(), bpms, Modifier.weight(0.82f)) {
                onBpmChange(it.toIntOrNull() ?: 100)
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            StudioFilterChip("Nhạc cụ", instrument, instruments, Modifier.weight(1f), onInstrumentChange)
            StudioFilterChip("Nhịp", groove, grooves, Modifier.weight(1.3f), onGrooveChange)
        }
    }
}
