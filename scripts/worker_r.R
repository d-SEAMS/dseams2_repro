#!/usr/bin/env Rscript
# Worker for dseams-r (R) CHILL+ parity & timing benchmark.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 6L) {
  stop("usage: worker_r.R <r_lib_dir> <fixture> <nframes> <atom_type> <reps> <threads>")
}

r_lib_dir <- args[[1]]
fixture <- args[[2]]
nframes <- as.integer(args[[3]])
atom_type <- as.integer(args[[4]])
reps <- as.integer(args[[5]])
nthreads <- as.integer(args[[6]])

suppressPackageStartupMessages({
  library(dseams, lib.loc = r_lib_dir)
  library(jsonlite)
})

dseams_threads(nthreads)

frames <- lapply(seq_len(nframes), function(f) {
  read_frame(fixture, frame = f, type = atom_type)
})

run_once <- function() {
  all_labels <- integer(0)
  counts <- list()
  for (fr in frames) {
    # Keep the OVITO rule fixed across arithmetic modes.
    ice <- chill_plus(fr, cutoff = 3.5, type = atom_type, graph = "cutoff", rule = "ovito-chill+")
    all_labels <- c(all_labels, as.integer(ice$label))
    tab <- table(ice$name)
    for (nm in names(tab)) {
      counts[[nm]] <- (if (is.null(counts[[nm]])) 0L else counts[[nm]]) + as.integer(tab[[nm]])
    }
  }
  tf <- tempfile(fileext = ".bin")
  on.exit(unlink(tf), add = TRUE)
  con <- file(tf, "wb")
  writeBin(all_labels, con, size = 4L, endian = "little")
  close(con)
  digest <- paste0("md5:", unname(tools::md5sum(tf)))
  list(digest = digest, counts = counts, total_atoms = length(all_labels))
}

ref <- run_once() # untimed warmup
times_ms <- numeric(reps)
for (r in seq_len(reps)) {
  t0 <- Sys.time()
  cur <- run_once()
  t1 <- Sys.time()
  if (!identical(cur$digest, ref$digest)) {
    stop("Non-deterministic R CHILL+ output")
  }
  times_ms[[r]] <- as.numeric(difftime(t1, t0, units = "secs")) * 1000.0
}

for (fr in frames) {
  ice <- chill_plus(fr, cutoff = 3.5, type = atom_type, graph = "cutoff", rule = "chill+")
  cat("PUBLISHED_CHILL_PLUS ", paste0(ice$label, collapse = ""), "\n", sep = "")
}

payload <- list(
  median_ms = stats::median(times_ms),
  mean_ms = mean(times_ms),
  times_ms = as.numeric(times_ms),
  total_atoms = as.integer(ref$total_atoms),
  counts = ref$counts,
  labels_sha256 = ref$digest,
  extra = list(
    r_version = R.version.string,
    dseams_version = as.character(dseams_version())
  )
)

cat(jsonlite::toJSON(payload, auto_unbox = TRUE, digits = 8), "\n", sep = "")
