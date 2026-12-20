use std::env;
use std::time::Instant;

const LABEL_NAMES: [&str; 9] = [
    "cubic",
    "hexagonal",
    "water",
    "interfacial",
    "clathrate",
    "interClathrate",
    "unclassified",
    "reCubic",
    "reHex",
];

fn fnv1a_i32(mut h: u64, vals: &[i32]) -> u64 {
    for &v in vals {
        for b in v.to_le_bytes() {
            h ^= u64::from(b);
            h = h.wrapping_mul(0x100000001b3);
        }
    }
    h
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 6 {
        eprintln!("usage: worker_rust <fixture> <nframes> <atom_type> <reps> <threads>");
        std::process::exit(2);
    }
    let fixture = &args[1];
    let nframes: i32 = args[2].parse().expect("nframes");
    let atom_type: i32 = args[3].parse().expect("atom_type");
    let reps: usize = args[4].parse().expect("reps");
    let threads: i32 = args[5].parse().expect("threads");

    seams::set_num_threads(threads).expect("set_num_threads");
    let mut systems = Vec::with_capacity(nframes as usize);
    for f in 1..=nframes {
        let mut sys = seams::System::new().expect("System::new");
        sys.read(fixture, f, atom_type).expect("System::read");
        systems.push(sys);
    }

    // Keep the OVITO rule fixed across arithmetic modes.
    let opts = seams::ChillOptions {
        cutoff: 3.5,
        species: atom_type,
        graph: seams::Graph::Cutoff,
        rule: seams::ChillRule::Ovito,
    };

    let run_once = |systems: &mut [seams::System]| -> (String, [i64; 9], usize) {
        let mut h: u64 = 0xcbf29ce484222325;
        let mut counts = [0i64; 9];
        let mut total = 0usize;
        for sys in systems.iter_mut() {
            let ice = sys.chill(&opts).expect("chill");
            h = fnv1a_i32(h, &ice.labels);
            total += ice.labels.len();
            for i in 0..9 {
                counts[i] += i64::from(ice.counts[i]);
            }
        }
        (format!("fnv1a64:{h:016x}"), counts, total)
    };

    let (ref_digest, ref_counts, total_atoms) = run_once(&mut systems); // warmup
    let mut times = Vec::with_capacity(reps);
    for _ in 0..reps {
        let t0 = Instant::now();
        let (cur_digest, _, _) = run_once(&mut systems);
        let dt_ms = t0.elapsed().as_secs_f64() * 1000.0;
        if cur_digest != ref_digest {
            eprintln!("Non-deterministic Rust CHILL output");
            std::process::exit(3);
        }
        times.push(dt_ms);
    }

    let published = seams::ChillOptions {
        rule: seams::ChillRule::Published,
        ..opts
    };
    for sys in &mut systems {
        let ice = sys.chill_plus(&published).expect("published CHILL+");
        let labels: String = ice
            .labels
            .iter()
            .map(|&v| char::from_digit(v as u32, 9).expect("ice label"))
            .collect();
        println!("PUBLISHED_CHILL_PLUS {labels}");
    }

    let mut sorted = times.clone();
    sorted.sort_by(|a, b| a.total_cmp(b));
    let median_ms = sorted[sorted.len() / 2];
    let mean_ms = times.iter().sum::<f64>() / (times.len() as f64);

    let counts_json: Vec<String> = LABEL_NAMES
        .iter()
        .enumerate()
        .filter(|(i, _)| ref_counts[*i] > 0)
        .map(|(i, name)| format!("\"{name}\":{}", ref_counts[i]))
        .collect();
    let times_json: Vec<String> = times.iter().map(|t| format!("{t:.6}")).collect();

    println!(
        "{{\"median_ms\":{median_ms:.6},\"mean_ms\":{mean_ms:.6},\"times_ms\":[{}],\"total_atoms\":{total_atoms},\"counts\":{{{}}},\"labels_sha256\":\"{ref_digest}\",\"extra\":{{\"seams_version\":\"{}\"}}}}",
        times_json.join(","),
        counts_json.join(","),
        seams::version()
    );
}
