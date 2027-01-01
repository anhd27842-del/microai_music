val midiFile = File(filesDir, "output.mid")
val sf2 = File(filesDir, "general_user.sf2")
// Copy soundfont từ assets → filesDir lần đầu
if (!sf2.exists()) {
    assets.open("general_user.sf2").use { input ->
        sf2.outputStream().use { output -> input.copyTo(output) }
    }
}

MidiPlayer.play(midiFile.absolutePath, sf2.absolutePath)
