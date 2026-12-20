#!/usr/bin/env julia
# The timed workload is CHILL. Published CHILL+ supplies the common labels.
# Runs when enable_julia=true on clusters whose EESSI/site stack ships Julia.

using SHA
using Statistics

if length(ARGS) != 5
    error("usage: worker_julia.jl <dseams_jl_dir> <fixture> <nframes> <atom_type> <reps>")
end

repo_dir = ARGS[1]
fixture = ARGS[2]
nframes = parse(Int, ARGS[3])
atom_type = parse(Int, ARGS[4])
reps = parse(Int, ARGS[5])

pushfirst!(LOAD_PATH, joinpath(repo_dir, "src"))
using Dseams

const LABEL_NAMES = (
    "cubic",
    "hexagonal",
    "water",
    "interfacial",
    "clathrate",
    "interClathrate",
    "unclassified",
    "reCubic",
    "reHex",
)

systems = [seams_system_read(System(), fixture, f, atom_type) for f in 1:nframes]

function run_once()
    ctx = SHA.SHA256_CTX()
    counts = Dict{String, Int}()
    total = 0
    for sys in systems
        # Keep the OVITO rule fixed across arithmetic modes.
        labels, cnts = seams_chill(sys; cutoff=3.5, type=atom_type, graph=0, rule=1)
        SHA.update!(ctx, reinterpret(UInt8, labels))
        total += length(labels)
        for i in 1:9
            c = Int(cnts[i])
            if c > 0
                nm = LABEL_NAMES[i]
                counts[nm] = get(counts, nm, 0) + c
            end
        end
    end
    return bytes2hex(SHA.digest!(ctx)), counts, total
end

ref_digest, ref_counts, total_atoms = run_once() # warmup
times_ms = Float64[]
for _ in 1:reps
    t0 = time_ns()
    cur_digest, _, _ = run_once()
    t1 = time_ns()
    cur_digest == ref_digest || error("Non-deterministic Julia CHILL output")
    push!(times_ms, (t1 - t0) / 1e6)
end

for index in 1:nframes
    frame = read_frame(fixture; frame=index, type=atom_type)
    ice = chill_plus(frame; cutoff=3.5, type=atom_type, graph="cutoff")
    println("PUBLISHED_CHILL_PLUS ", join(ice.labels))
end

med = median(times_ms)
mn = mean(times_ms)
ks = sort(collect(keys(ref_counts)))
counts_str = join(["\"$(k)\":$(ref_counts[k])" for k in ks], ",")
times_str = join([string(round(t; digits=6)) for t in times_ms], ",")
println("{\"median_ms\":$(round(med; digits=6)),\"mean_ms\":$(round(mn; digits=6)),\"times_ms\":[$(times_str)],\"total_atoms\":$(total_atoms),\"counts\":{$(counts_str)},\"labels_sha256\":\"$(ref_digest)\",\"extra\":{\"julia_version\":\"$(VERSION)\"}}")
