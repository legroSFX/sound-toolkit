extends Node
func _ready() -> void:
	var ok := true
	for ev in ["arrow_shot", "coin_pickup"]:
		if not SoundBank.has_event(ev):
			print("FAIL missing event ", ev); ok = false
	var seen := []
	var last := -1
	var repeats := 0
	var order := []
	for i in 60:
		var p: AudioStreamPlayer = SoundBank.play("arrow_shot")
		var idx: int = SoundBank._last["arrow_shot"]
		if idx == last: repeats += 1
		last = idx
		order.append(idx)
		if not seen.has(idx): seen.append(idx)
		if p == null or p.stream == null: ok = false
		if absf(p.pitch_scale - 1.0) > 0.0301 or absf(p.volume_db) > 1.0001: ok = false; print("FAIL jitter ", p.pitch_scale, " ", p.volume_db)
	print("takes used: ", seen.size(), " repeats in a row: ", repeats, " events: ", SoundBank._takes.keys())
	if seen.size() != 3 or repeats != 0: ok = false
	for b in range(0, 60, 3):                       # shuffle bag: each block of 3 plays all 3 takes
		var block := [order[b], order[b + 1], order[b + 2]]
		block.sort()
		if block != [0, 1, 2]: ok = false; print("FAIL bag at ", b, " ", block)
	print("GODOT_TEST_", "PASS" if ok else "FAIL")
	get_tree().quit(0 if ok else 1)

