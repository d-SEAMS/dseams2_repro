-- Worker for yodaStruct (Lua 5.4) CHILL+ parity & timing benchmark.
local dseams = require("dseams")

local fixture = assert(arg[1], "missing fixture path")
local nframes = assert(tonumber(arg[2]), "missing nframes")
local atom_type = assert(tonumber(arg[3]), "missing atom_type")
local reps = assert(tonumber(arg[4]), "missing reps")

local clouds = {}
for f = 1, nframes do
  clouds[f] = dseams.read(fixture, {frame = f, type = atom_type})
end

local function fnv1a_update(h, s)
  for i = 1, #s do
    h = (h ~ string.byte(s, i)) * 0x100000001b3
  end
  return h
end

local function run_once()
  local h = -3750763034362895579 -- 0xcbf29ce484222325 as signed 64-bit
  local counts = {}
  local total = 0
  for f = 1, nframes do
    local labels = dseams.chill_plus(clouds[f], {type = atom_type, cutoff = 3.5})
    for i = 1, #labels do
      local lab = tostring(labels[i])
      counts[lab] = (counts[lab] or 0) + 1
      h = fnv1a_update(h, lab)
      h = fnv1a_update(h, ",")
      total = total + 1
    end
  end
  return string.format("fnv1a64:%016x", h), counts, total
end

local ref_digest, ref_counts, total_atoms = run_once() -- untimed warmup
local times = {}
for r = 1, reps do
  local t0 = os.clock()
  local cur_digest = run_once()
  local t1 = os.clock()
  assert(cur_digest == ref_digest, "Non-deterministic Lua CHILL+ output")
  times[r] = (t1 - t0) * 1000.0
end

-- The integer codes follow seams_label in the C API.
local codes = {
  cubic = 0, hexagonal = 1, water = 2, interfacial = 3, clathrate = 4,
  interClathrate = 5, unclassified = 6, reCubic = 7, reHex = 8
}
for f = 1, nframes do
  local labels = dseams.chill_plus(clouds[f], {type = atom_type, cutoff = 3.5})
  local digits = {}
  for i = 1, #labels do
    digits[i] = assert(codes[tostring(labels[i])], "unknown ice label")
  end
  print("PUBLISHED_CHILL_PLUS " .. table.concat(digits))
end

table.sort(times)
local median_ms = times[math.floor(#times / 2) + 1]
local sum_ms = 0.0
for i = 1, #times do sum_ms = sum_ms + times[i] end
local mean_ms = sum_ms / #times

local keys = {}
for k in pairs(ref_counts) do keys[#keys + 1] = k end
table.sort(keys)
local count_parts = {}
for i = 1, #keys do
  count_parts[i] = string.format('"%s":%d', keys[i], ref_counts[keys[i]])
end
local time_parts = {}
for i = 1, #times do
  time_parts[i] = string.format("%.6f", times[i])
end

io.write(string.format(
  '{"median_ms":%.6f,"mean_ms":%.6f,"times_ms":[%s],"total_atoms":%d,"counts":{%s},"labels_sha256":"%s","extra":{"lua_version":"%s"}}\n',
  median_ms,
  mean_ms,
  table.concat(time_parts, ","),
  total_atoms,
  table.concat(count_parts, ","),
  ref_digest,
  _VERSION
))
