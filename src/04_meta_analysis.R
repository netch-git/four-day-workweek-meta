#!/usr/bin/env Rscript
# 04_meta_analysis.R
# Outcome-separated three-level meta-analysis (REML + CR2 RVE)
# integrated with OECD annual hours & Eurostat lfsa_ewhun2 baseline panels.
#
# Inputs:
#   - data/processed/coded_studies.csv (copied & completed from protocol/coding_sheet_template.csv)
#   - data/processed/oecd_annual_hours_clean.csv (optional, from src/01_fetch_macro_hours.py)
#   - data/processed/eurostat_lfsa_ewhun2_clean.csv (optional, from src/01_fetch_macro_hours.py)
#
# Outputs (audited):
#   - audited_outputs/tables/meta_pooled_results.csv
#   - audited_outputs/tables/meta_moderator_tests.csv
#   - audited_outputs/tables/meta_publication_bias.csv
#   - audited_outputs/tables/meta_leave_one_out.csv
#   - audited_outputs/figures/forest_<outcome_domain>.png (300 DPI)
#   - audited_outputs/figures/funnel_<outcome_domain>.png (300 DPI)

set.seed(42)

required_pkgs <- c("metafor", "clubSandwich")
missing_pkgs <- required_pkgs[!vapply(required_pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing_pkgs) > 0) {
  stop(
    paste0(
      "Missing required R packages: ", paste(missing_pkgs, collapse = ", "),
      "\nInstall with: install.packages(c('", paste(missing_pkgs, collapse = "', '"), "'))"
    ),
    call. = FALSE
  )
}

suppressPackageStartupMessages({
  library(metafor)
  library(clubSandwich)
})

coded_path <- "data/processed/coded_studies.csv"
oecd_path <- "data/processed/oecd_annual_hours_clean.csv"
eurostat_path <- "data/processed/eurostat_lfsa_ewhun2_clean.csv"
out_tables <- "audited_outputs/tables"
out_figs <- "audited_outputs/figures"

dir.create(out_tables, recursive = TRUE, showWarnings = FALSE)
dir.create(out_figs, recursive = TRUE, showWarnings = FALSE)

if (!file.exists(coded_path)) {
  message("[INFO] Coded dataset not found: ", coded_path)
  message("[INFO] Copy protocol/coding_sheet_template.csv -> data/processed/coded_studies.csv after screening.")
  quit(save = "no", status = 0)
}

df <- read.csv(coded_path, stringsAsFactors = FALSE, na.strings = c("", "NA", "NaN"))
if (nrow(df) == 0) {
  message("[INFO] data/processed/coded_studies.csv is empty (0 rows). Add coded studies and re-run.")
  quit(save = "no", status = 0)
}

# Assign unique effect-size ID for three-level nesting (study_id / effect_id)
df$effect_id <- seq_len(nrow(df))

# Numeric coercion helper
num_cols <- c(
  "hedges_g", "hedges_g_var", "hours_cut_weekly", "follow_up_months",
  "mean_pre", "sd_pre", "n_pre", "mean_post", "sd_post", "n_post",
  "data_collection_year"
)
for (col in num_cols) {
  if (col %in% names(df)) {
    df[[col]] <- suppressWarnings(as.numeric(df[[col]]))
  }
}

# Derive Hedges' g (SMD) from pre/post M, SD, N where direct g is missing
need_calc <- (is.na(df$hedges_g) | is.na(df$hedges_g_var)) &
  !is.na(df$mean_pre) & !is.na(df$sd_pre) & !is.na(df$n_pre) &
  !is.na(df$mean_post) & !is.na(df$sd_post) & !is.na(df$n_post)

if (any(need_calc)) {
  es <- escalc(
    measure = "SMD",
    m1i = df$mean_post[need_calc],
    sd1i = df$sd_post[need_calc],
    n1i = df$n_post[need_calc],
    m2i = df$mean_pre[need_calc],
    sd2i = df$sd_pre[need_calc],
    n2i = df$n_pre[need_calc]
  )
  df$hedges_g[need_calc] <- as.numeric(es$yi)
  df$hedges_g_var[need_calc] <- as.numeric(es$vi)
}

df$yi <- df$hedges_g
df$vi <- df$hedges_g_var
df <- df[!is.na(df$yi) & !is.na(df$vi) & df$vi > 0, , drop = FALSE]

if (nrow(df) < 3) {
  message("[INFO] Fewer than 3 valid effect sizes (", nrow(df), "). Meta-analysis skipped.")
  quit(save = "no", status = 0)
}

# Merge macro baseline working hours (with fallback year lag <= 2 years)
attach_baseline <- function(studies, panel_path, value_col, out_col, max_lag = 2) {
  studies[[out_col]] <- NA_real_
  if (!file.exists(panel_path) || !("iso3_country_code" %in% names(studies))) {
    return(studies)
  }
  panel <- read.csv(panel_path, stringsAsFactors = FALSE)
  if (!all(c("iso3_country_code", "data_collection_year", value_col) %in% names(panel))) {
    return(studies)
  }
  panel$data_collection_year <- suppressWarnings(as.integer(panel$data_collection_year))
  panel[[value_col]] <- suppressWarnings(as.numeric(panel[[value_col]]))
  panel_agg <- aggregate(
    panel[[value_col]],
    by = list(iso3 = panel$iso3_country_code, year = panel$data_collection_year),
    FUN = function(x) mean(x, na.rm = TRUE)
  )
  names(panel_agg)[3] <- "val"

  for (i in seq_len(nrow(studies))) {
    iso <- studies$iso3_country_code[i]
    yr <- suppressWarnings(as.integer(studies$data_collection_year[i]))
    if (is.na(iso) || iso == "" || is.na(yr)) next
    for (lag in 0:max_lag) {
      hit <- panel_agg[panel_agg$iso3 == iso & panel_agg$year == (yr - lag), "val"]
      if (length(hit) > 0 && is.finite(hit[1])) {
        studies[[out_col]][i] <- hit[1]
        break
      }
    }
  }
  studies
}

df <- attach_baseline(df, oecd_path, "avg_annual_hours_actually_worked", "oecd_baseline_annual_hours")
df <- attach_baseline(df, eurostat_path, "avg_usual_weekly_hours", "eurostat_baseline_weekly_hours")

# Helper: compute Higgins' I^2 split across Level 2 (within-study) and Level 3 (between-study)
compute_i2_3level <- function(fit, vi) {
  W <- diag(1 / vi)
  X <- model.matrix(fit)
  P <- W - W %*% X %*% solve(t(X) %*% W %*% X) %*% t(X) %*% W
  k <- fit$k
  p <- fit$p
  v_typ <- (k - p) / sum(diag(P))
  s2 <- fit$sigma2
  total_var <- sum(s2) + v_typ
  list(
    i2_level2_pct = 100 * s2[2] / total_var,
    i2_level3_pct = 100 * s2[1] / total_var,
    i2_total_pct = 100 * sum(s2) / total_var
  )
}

domains <- unique(df$outcome_domain)
domains <- domains[!is.na(domains) & domains != ""]

pooled_rows <- list()
mod_rows <- list()
bias_rows <- list()
loo_rows <- list()

for (dom in domains) {
  sub <- df[df$outcome_domain == dom, , drop = FALSE]
  n_studies <- length(unique(sub$study_id))
  k_es <- nrow(sub)
  if (k_es < 3 || n_studies < 2) {
    message("[SKIP] Domain '", dom, "' has insufficient data (studies=", n_studies, ", k=", k_es, ").")
    next
  }

  fit <- tryCatch(
    rma.mv(
      yi = yi,
      V = vi,
      random = ~ 1 | study_id / effect_id,
      data = sub,
      method = "REML",
      test = "t"
    ),
    error = function(e) {
      message("[WARN] 3-level model failed for '", dom, "': ", e$message)
      NULL
    }
  )
  if (is.null(fit)) next

  cr2 <- tryCatch(
    coef_test(fit, vcov = "CR2", cluster = sub$study_id),
    error = function(e) NULL
  )
  i2 <- compute_i2_3level(fit, sub$vi)
  pred <- predict(fit)

  pooled_rows[[length(pooled_rows) + 1]] <- data.frame(
    outcome_domain = dom,
    n_studies = n_studies,
    k_effect_sizes = k_es,
    hedges_g = as.numeric(fit$beta[1]),
    se_reml = as.numeric(fit$se[1]),
    p_reml = as.numeric(fit$pval[1]),
    se_cr2 = if (!is.null(cr2)) as.numeric(cr2$SE[1]) else NA_real_,
    p_cr2 = if (!is.null(cr2)) as.numeric(cr2$p_Satt[1]) else NA_real_,
    ci_lb = as.numeric(fit$ci.lb[1]),
    ci_ub = as.numeric(fit$ci.ub[1]),
    pi_lb = as.numeric(pred$pi.lb),
    pi_ub = as.numeric(pred$pi.ub),
    q_stat = as.numeric(fit$QE),
    q_pval = as.numeric(fit$QEp),
    sigma2_between_study = as.numeric(fit$sigma2[1]),
    sigma2_within_study = as.numeric(fit$sigma2[2]),
    i2_level3_pct = i2$i2_level3_pct,
    i2_level2_pct = i2$i2_level2_pct,
    i2_total_pct = i2$i2_total_pct,
    stringsAsFactors = FALSE
  )

  # Publication bias: multilevel Egger-type test using SE = sqrt(vi)
  sub$sei <- sqrt(sub$vi)
  egger <- tryCatch(
    rma.mv(
      yi = yi,
      V = vi,
      mods = ~ sei,
      random = ~ 1 | study_id / effect_id,
      data = sub,
      method = "REML",
      test = "t"
    ),
    error = function(e) NULL
  )
  if (!is.null(egger)) {
    bias_rows[[length(bias_rows) + 1]] <- data.frame(
      outcome_domain = dom,
      k_effect_sizes = k_es,
      egger_slope = as.numeric(egger$beta[2]),
      egger_se = as.numeric(egger$se[2]),
      egger_pval = as.numeric(egger$pval[2]),
      stringsAsFactors = FALSE
    )
  }

  # Moderator tests (schedule_type, pay_maintained, selection_type, oecd_baseline_annual_hours)
  for (mod_name in c("schedule_type", "pay_maintained", "selection_type", "hours_cut_weekly", "follow_up_months", "oecd_baseline_annual_hours")) {
    if (!(mod_name %in% names(sub))) next
    msub <- sub[!is.na(sub[[mod_name]]) & sub[[mod_name]] != "", , drop = FALSE]
    if (nrow(msub) < 4 || length(unique(msub[[mod_name]])) < 2) next
    form <- as.formula(paste("~", mod_name))
    mfit <- tryCatch(
      rma.mv(
        yi = yi,
        V = vi,
        mods = form,
        random = ~ 1 | study_id / effect_id,
        data = msub,
        method = "REML",
        test = "t"
      ),
      error = function(e) NULL
    )
    if (!is.null(mfit)) {
      mod_rows[[length(mod_rows) + 1]] <- data.frame(
        outcome_domain = dom,
        moderator = mod_name,
        k_used = nrow(msub),
        qm_stat = as.numeric(mfit$QM),
        qm_df = as.numeric(mfit$QMdf[1]),
        qm_pval = as.numeric(mfit$QMp),
        stringsAsFactors = FALSE
      )
    }
  }

  # Leave-one-study-out sensitivity
  for (st in unique(sub$study_id)) {
    lsub <- sub[sub$study_id != st, , drop = FALSE]
    if (nrow(lsub) < 2 || length(unique(lsub$study_id)) < 2) next
    lfit <- tryCatch(
      rma.mv(yi = yi, V = vi, random = ~ 1 | study_id / effect_id, data = lsub, method = "REML", test = "t"),
      error = function(e) NULL
    )
    if (!is.null(lfit)) {
      loo_rows[[length(loo_rows) + 1]] <- data.frame(
        outcome_domain = dom,
        omitted_study_id = st,
        hedges_g = as.numeric(lfit$beta[1]),
        ci_lb = as.numeric(lfit$ci.lb[1]),
        ci_ub = as.numeric(lfit$ci.ub[1]),
        stringsAsFactors = FALSE
      )
    }
  }

  # Save 300 DPI forest & contour-enhanced funnel plots
  safe_dom <- gsub("[^a-zA-Z0-9_-]", "_", dom)
  png(file.path(out_figs, paste0("forest_", safe_dom, ".png")), width = 2400, height = max(1400, 120 * k_es + 600), res = 300)
  forest(fit, slab = paste0(sub$study_id, " (", sub$year, ")"), xlab = "Hedges' g", main = paste("3-Level Meta-Analysis:", dom))
  dev.off()

  png(file.path(out_figs, paste0("funnel_", safe_dom, ".png")), width = 2000, height = 1600, res = 300)
  funnel(fit, level = c(90, 95, 99), shade = c("white", "gray75", "gray55"), refline = 0, legend = TRUE, main = paste("Contour-Enhanced Funnel:", dom))
  dev.off()
}

if (length(pooled_rows) > 0) {
  write.csv(do.call(rbind, pooled_rows), file.path(out_tables, "meta_pooled_results.csv"), row.names = FALSE)
}
if (length(mod_rows) > 0) {
  write.csv(do.call(rbind, mod_rows), file.path(out_tables, "meta_moderator_tests.csv"), row.names = FALSE)
}
if (length(bias_rows) > 0) {
  write.csv(do.call(rbind, bias_rows), file.path(out_tables, "meta_publication_bias.csv"), row.names = FALSE)
}
if (length(loo_rows) > 0) {
  write.csv(do.call(rbind, loo_rows), file.path(out_tables, "meta_leave_one_out.csv"), row.names = FALSE)
}

message("[DONE] Meta-analysis outputs written to ", out_tables, " and ", out_figs)
