extends Node
## SoundBank.gd - plays composed/exported sounds (<event>_01.wav .. _NN.wav) with natural variation.
## Add as an Autoload named "SoundBank", then call:  SoundBank.play("arrow_shoot")  or  SoundBank.play_at("explosion_big", global_position)
## - random take each call, never the same take twice in a row
## - +-3 % pitch and +-1 dB volume jitter
## - plays on the "SFX" bus when it exists (falls back to Master)
## - a small pool of players, so overlapping sounds do not cut each other off

const AUDIO_DIR := "res://audio/"
const POOL_SIZE := 16
const PITCH_JITTER := 0.03
const VOLUME_JITTER_DB := 1.0

var _takes: Dictionary = {}      # event -> Array[AudioStream]
var _bags: Dictionary = {}       # event -> takes not yet played in this round
var _last: Dictionary = {}       # event -> index of the last played take
var _pool: Array[AudioStreamPlayer] = []
var _bus := "Master"

func _ready() -> void:
	randomize()
	if AudioServer.get_bus_index("SFX") != -1:
		_bus = "SFX"
	for i in POOL_SIZE:
		var p := AudioStreamPlayer.new()
		p.bus = _bus
		add_child(p)
		_pool.append(p)
	_scan()

func _scan() -> void:
	var dir := DirAccess.open(AUDIO_DIR)
	if dir == null:
		push_warning("SoundBank: folder %s not found" % AUDIO_DIR)
		return
	var names: Array[String] = []
	for f in dir.get_files():
		if f.ends_with(".import"):
			f = f.trim_suffix(".import")          # exported games only ship the .import stubs
		elif not (f.ends_with(".wav") or f.ends_with(".ogg")):
			continue
		if not names.has(f):
			names.append(f)
	names.sort()
	for f in names:
		var ev := f.get_basename()
		var idx := ev.rfind("_")
		if idx == -1:
			continue
		ev = ev.substr(0, idx)
		var s := load(AUDIO_DIR + f)
		if s is AudioStream:
			if not _takes.has(ev):
				_takes[ev] = []
			_takes[ev].append(s)

func has_event(event: String) -> bool:
	return _takes.has(event)

func _pick(event: String, n: int) -> int:
	## Shuffle bag: every take plays once before any take repeats; the first take of a new bag is never the one just played.
	var bag: Array = _bags.get(event, [])
	if bag.is_empty():
		bag = range(n)
		bag.shuffle()
		if n > 1 and bag[bag.size() - 1] == _last.get(event, -1):
			var j := randi() % (n - 1)
			var t = bag[j]; bag[j] = bag[n - 1]; bag[n - 1] = t     # swap so the end (played first) differs
	var i: int = bag.pop_back()
	_bags[event] = bag
	_last[event] = i
	return i

func play(event: String, volume_db: float = 0.0) -> AudioStreamPlayer:
	if not _takes.has(event):
		push_warning("SoundBank: unknown event '%s'" % event)
		return null
	var list: Array = _takes[event]
	var i := _pick(event, list.size())
	var p := _free_player()
	p.stream = list[i]
	p.pitch_scale = 1.0 + randf_range(-PITCH_JITTER, PITCH_JITTER)
	p.volume_db = volume_db + randf_range(-VOLUME_JITTER_DB, VOLUME_JITTER_DB)
	p.play()
	return p

func play_at(event: String, position: Vector2, volume_db: float = 0.0) -> void:
	## 2D positional one-shot (uses a temporary AudioStreamPlayer2D).
	if not _takes.has(event):
		return
	var list: Array = _takes[event]
	var i := _pick(event, list.size())
	var p := AudioStreamPlayer2D.new()
	p.stream = list[i]
	p.bus = _bus
	p.global_position = position
	p.pitch_scale = 1.0 + randf_range(-PITCH_JITTER, PITCH_JITTER)
	p.volume_db = volume_db + randf_range(-VOLUME_JITTER_DB, VOLUME_JITTER_DB)
	add_child(p)
	p.finished.connect(p.queue_free)
	p.play()

func _free_player() -> AudioStreamPlayer:
	for p in _pool:
		if not p.playing:
			return p
	return _pool[0]       # all busy: steal the first one
