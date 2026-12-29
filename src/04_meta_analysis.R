#!/usr/bin/env Rscript
# 04_meta_analysis.R
# Three-level REML + CR2 cluster-robust meta-analysis separating
# pay-preserving/hour-reduction schedules from compressed workweeks,
# integrated with OECD annual hours & Eurostat lfsa_ewhun2 panels.
#
# Inputs:
#   - data/processed/coded_studies.csv
#   - data/processed/oecd_annual_hours_clean.csv (optional)
#   - data/processed/eurostat_lfsa_ewhun2_clean.csv (optional)
#
# Outputs (audited CSVs in audited_outputs/tables/):
#   - macro_panel_merge_summary.csv
#   - meta_pooled_results.csv
#   - meta_moderator_tests.csv
#   - meta_publication_bias.csv
#   - meta_leave_one_out.csv
#   - meta_sensitivity_checks.csv

set.seed(42)

user_lib <- path.expand("~/R/library")
if (dir.exists(user_lib)) {
  .libPaths(c(user_lib, .libPaths()))
}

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
dir.create(out_tables, recursive = TRUE, showWarnings = FALSE)

if (!file.exists(coded_path)) {
  stop("Coded dataset not found: ", coded_path, call. = FALSE)
}

df <- read.csv(coded_path, stringsAsFactors = FALSE, na.strings = c("", "NA", "NaN"))
if (nrow(df) == 0) {
  stop("Coded dataset is empty: ", coded_path, call. = FALSE)
}

# Cluster identifier (independent trial cohort)
if (!("trial_cluster_id" %in% names(df))) {
  df$trial_cluster_id <- df$study_id
}
df$trial_cluster_id[is.na(df$trial_cluster_id) | df$trial_cluster_id == ""] <- df$study_id[is.na(df$trial_cluster_id) | df$trial_cluster_id == ""]
df$effect_id <- seq_len(nrow(df))

# Numeric coercion
num_cols <- c(
  "hedges_g", "hedges_g_var", "hedges_g_var_r30", "hedges_g_var_r70",
  "hours_before_weekly", "hours_after_weekly", "hours_cut_weekly",
  "follow_up_months", "data_collection_year"
)
for (col in num_cols) {
  if (col %in% names(df)) {
    df[[col]] <- suppressWarnings(as.numeric(df[[col]]))
  }
}

df$yi <- df$hedges_g
df$vi <- df$hedges_g_var
df <- df[!is.na(df$yi) & !is.na(df$vi) & df$vi > 0, , drop = FALSE]
df$sei <- sqrt(df$vi)
df$is_controlled_longitudinal <- df$study_design %in% c("rct", "cluster_rct", "quasi_experimental_controlled")

# Merge Risk of Bias appraisal (RoB 2 & ROBINS-I)
rob_path <- file.path(out_tables, "risk_of_bias_table.csv")
if (file.exists(rob_path)) {
  rob_df <- read.csv(rob_path, stringsAsFactors = FALSE)
  df <- merge(
    df,
    rob_df[, c("study_id", "rob_tool", "overall_rob", "rob_tier")],
    by = "study_id",
    all.x = TRUE
  )
} else {
  df$rob_tool <- NA_character_
  df$overall_rob <- NA_character_
  df$rob_tier <- NA_character_
}

# ---- Macro Baseline Working Hours Merge (lag 0..2 years) ----
attach_oecd <- function(studies, panel_path, max_lag = 2) {
  studies$oecd_baseline_annual_hours <- NA_real_
  studies$oecd_match_year <- NA_integer_
  studies$oecd_lag_years <- NA_integer_
  if (!file.exists(panel_path)) return(studies)

  panel <- read.csv(panel_path, stringsAsFactors = FALSE)
  panel$data_collection_year <- suppressWarnings(as.integer(panel$data_collection_year))
  panel$avg_annual_hours_actually_worked <- suppressWarnings(as.numeric(panel$avg_annual_hours_actually_worked))
  panel_agg <- aggregate(
    panel$avg_annual_hours_actually_worked,
    by = list(iso3 = panel$iso3_country_code, year = panel$data_collection_year),
    FUN = function(x) mean(x, na.rm = TRUE)
  )
  names(panel_agg)[3] <- "val"

  for (i in seq_len(nrow(studies))) {
    iso <- studies$iso3_country_code[i]
    yr <- suppressWarnings(as.integer(studies$data_collection_year[i]))
    if (is.na(iso) || iso == "" || is.na(yr)) next
    for (lag in 0:max_lag) {
      hit <- panel_agg[panel_agg$iso3 == iso & panel_agg$year == (yr - lag), ]
      if (nrow(hit) > 0 && is.finite(hit$val[1])) {
        studies$oecd_baseline_annual_hours[i] <- hit$val[1]
        studies$oecd_match_year[i] <- hit$year[1]
        studies$oecd_lag_years[i] <- lag
        break
      }
    }
  }
  studies
}

attach_eurostat <- function(studies, panel_path, max_lag = 2) {
  studies$eurostat_baseline_weekly_hours <- NA_real_
  studies$eurostat_match_year <- NA_integer_
  studies$eurostat_lag_years <- NA_integer_
  if (!file.exists(panel_path)) return(studies)

  panel <- read.csv(panel_path, stringsAsFactors = FALSE, colClasses = "character", na.strings = c("", "NA", "NaN"))
  # Strict Eurostat LFS filter: total economy, employees+self-employed (EMP), full-time, age 15-64, total sex
  keep <- !is.na(panel$nace_r2) & panel$nace_r2 == "TOTAL" &
    !is.na(panel$wstatus) & panel$wstatus == "EMP" &
    !is.na(panel$worktime) & panel$worktime == "FT" &
    !is.na(panel$age) & panel$age == "Y15-64" &
    !is.na(panel$sex) & panel$sex == "T"
  panel <- panel[keep, , drop = FALSE]
  if (nrow(panel) == 0) return(studies)
  panel$data_collection_year <- suppressWarnings(as.integer(panel$data_collection_year))
  panel$avg_usual_weekly_hours <- suppressWarnings(as.numeric(panel$avg_usual_weekly_hours))
  panel_agg <- aggregate(
    panel$avg_usual_weekly_hours,
    by = list(iso3 = panel$iso3_country_code, year = panel$data_collection_year),
    FUN = function(x) mean(x, na.rm = TRUE)
  )
  names(panel_agg)[3] <- "val"

  for (i in seq_len(nrow(studies))) {
    iso <- studies$iso3_country_code[i]
    yr <- suppressWarnings(as.integer(studies$data_collection_year[i]))
    if (is.na(iso) || iso == "" || is.na(yr)) next
    for (lag in 0:max_lag) {
      hit <- panel_agg[panel_agg$iso3 == iso & panel_agg$year == (yr - lag), ]
      if (nrow(hit) > 0 && is.finite(hit$val[1])) {
        studies$eurostat_baseline_weekly_hours[i] <- hit$val[1]
        studies$eurostat_match_year[i] <- hit$year[1]
        studies$eurostat_lag_years[i] <- lag
        break
      }
    }
  }
  studies
}

df <- attach_oecd(df, oecd_path)
df <- attach_eurostat(df, eurostat_path)

# Save macro merge summary (one row per study/cluster/year combination)
macro_cols <- c(
  "trial_cluster_id", "study_id", "iso3_country_code", "data_collection_year",
  "schedule_type", "hours_before_weekly", "hours_cut_weekly",
  "oecd_baseline_annual_hours", "oecd_match_year", "oecd_lag_years",
  "eurostat_baseline_weekly_hours", "eurostat_match_year", "eurostat_lag_years"
)
macro_summary <- unique(df[, macro_cols, drop = FALSE])
macro_summary <- macro_summary[order(macro_summary$schedule_type, macro_summary$trial_cluster_id, macro_summary$data_collection_year), ]
write.csv(macro_summary, file.path(out_tables, "macro_panel_merge_summary.csv"), row.names = FALSE)

# ---- Helpers ----
safe_round <- function(x, d = 5) {
  if (is.null(x) || length(x) == 0 || !is.finite(x[1])) return(NA_real_)
  round(as.numeric(x[1]), d)
}

compute_i2_3level <- function(fit, vi) {
  out <- list(i2_l2 = NA_real_, i2_l3 = NA_real_, i2_tot = NA_real_)
  tryCatch({
    W <- diag(1 / vi, nrow = length(vi))
    X <- model.matrix(fit)
    XtWX_inv <- solve(t(X) %*% W %*% X)
    P <- W - W %*% X %*% XtWX_inv %*% t(X) %*% W
    trP <- sum(diag(P))
    if (!is.finite(trP) || trP <= 0) return(out)
    v_typ <- (fit$k - fit$p) / trP
    s2 <- fit$sigma2
    tot <- sum(s2) + v_typ
    if (!is.finite(tot) || tot <= 0) return(out)
    out$i2_l3 <- 100 * s2[1] / tot
    out$i2_l2 <- 100 * s2[2] / tot
    out$i2_tot <- 100 * sum(s2) / tot
    out
  }, error = function(e) out)
}

fit_pooled_stratum <- function(sub, stratum_label, domain_label, schedule_label = "all", source_label = "all", yi_col = "yi", vi_col = "vi") {
  sub$yi_use <- sub[[yi_col]]
  sub$vi_use <- sub[[vi_col]]
  sub <- sub[!is.na(sub$yi_use) & !is.na(sub$vi_use) & sub$vi_use > 0, , drop = FALSE]
  k_es <- nrow(sub)
  n_papers <- length(unique(sub$study_id))
  n_clusters <- length(unique(sub$trial_cluster_id))
  if (k_es < 2) return(NULL)

  use_3level <- (n_clusters >= 2 && k_es >= 3)
  model_type <- if (use_3level) "3level_REML" else "2level_REML"

  fit <- NULL
  if (use_3level) {
    fit <- tryCatch(
      rma.mv(
        yi = yi_use, V = vi_use,
        random = ~ 1 | trial_cluster_id / effect_id,
        data = sub, method = "REML", test = "t",
        control = list(optimizer = "optim")
      ),
      error = function(e) {
        tryCatch(
          rma.mv(
            yi = yi_use, V = vi_use,
            random = ~ 1 | trial_cluster_id / effect_id,
            data = sub, method = "REML", test = "t",
            control = list(optimizer = "nlminb")
          ),
          error = function(e2) NULL
        )
      }
    )
  }
  if (is.null(fit)) {
    model_type <- "2level_REML_fallback"
    fit <- tryCatch(
      rma(yi = yi_use, vi = vi_use, data = sub, method = "REML", test = "t"),
      error = function(e) NULL
    )
  }
  if (is.null(fit)) return(NULL)

  se_cr2 <- df_cr2 <- p_cr2 <- ci_lb_cr2 <- ci_ub_cr2 <- NA_real_
  if (use_3level && inherits(fit, "rma.mv") && n_clusters >= 3) {
    ct <- tryCatch(coef_test(fit, vcov = "CR2", cluster = sub$trial_cluster_id), error = function(e) NULL)
    ci <- tryCatch(conf_int(fit, vcov = "CR2", cluster = sub$trial_cluster_id), error = function(e) NULL)
    if (!is.null(ct) && nrow(ct) >= 1) {
      se_cr2 <- safe_round(ct$SE[1])
      df_cr2 <- safe_round(ct$df_Satt[1], 3)
      p_cr2 <- safe_round(ct$p_Satt[1], 6)
    }
    if (!is.null(ci) && nrow(ci) >= 1) {
      ci_lb_cr2 <- safe_round(ci$CI_L[1])
      ci_ub_cr2 <- safe_round(ci$CI_U[1])
    }
  }

  pred <- tryCatch(predict(fit), error = function(e) list(pi.lb = NA_real_, pi.ub = NA_real_))
  if (inherits(fit, "rma.mv")) {
    i2 <- compute_i2_3level(fit, sub$vi_use)
    s2_l3 <- safe_round(fit$sigma2[1], 6)
    s2_l2 <- safe_round(fit$sigma2[2], 6)
    i2_l3 <- safe_round(i2$i2_l3, 2)
    i2_l2 <- safe_round(i2$i2_l2, 2)
    i2_tot <- safe_round(i2$i2_tot, 2)
  } else {
    s2_l3 <- safe_round(fit$tau2, 6)
    s2_l2 <- 0.0
    i2_l3 <- safe_round(fit$I2, 2)
    i2_l2 <- 0.0
    i2_tot <- safe_round(fit$I2, 2)
  }

  data.frame(
    stratum = stratum_label,
    outcome_domain = domain_label,
    schedule_type = schedule_label,
    outcome_source = source_label,
    n_papers = n_papers,
    n_clusters = n_clusters,
    k_effect_sizes = k_es,
    hedges_g = safe_round(fit$beta[1]),
    se_reml = safe_round(fit$se[1]),
    p_reml = safe_round(fit$pval[1], 6),
    ci_lb_reml = safe_round(fit$ci.lb[1]),
    ci_ub_reml = safe_round(fit$ci.ub[1]),
    se_cr2 = se_cr2,
    df_cr2 = df_cr2,
    p_cr2 = p_cr2,
    ci_lb_cr2 = ci_lb_cr2,
    ci_ub_cr2 = ci_ub_cr2,
    pi_lb = safe_round(pred$pi.lb),
    pi_ub = safe_round(pred$pi.ub),
    q_stat = safe_round(fit$QE, 3),
    q_pval = safe_round(fit$QEp, 6),
    sigma2_l3 = s2_l3,
    sigma2_l2 = s2_l2,
    i2_level3_pct = i2_l3,
    i2_level2_pct = i2_l2,
    i2_total_pct = i2_tot,
    model_type = model_type,
    stringsAsFactors = FALSE
  )
}

# ---- 1. Pooled Results (Overall + Stratified) ----
pooled_rows <- list()
domains <- c("wellbeing_burnout", "productivity", "job_satisfaction_retention")

# (a) Overall by domain + all combined
for (dom in domains) {
  r <- fit_pooled_stratum(df[df$outcome_domain == dom, ], paste0("domain__", dom), dom, "all", "all")
  if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
}
r_all <- fit_pooled_stratum(df, "domain__all_outcomes_combined", "all_outcomes_combined", "all", "all")
if (!is.null(r_all)) pooled_rows[[length(pooled_rows) + 1]] <- r_all

# (b) Domain x schedule_type
for (dom in c(domains, "all_outcomes_combined")) {
  dsub <- if (dom == "all_outcomes_combined") df else df[df$outcome_domain == dom, ]
  for (sch in c("hour_reduction", "compressed")) {
    ssub <- dsub[dsub$schedule_type == sch, ]
    r <- fit_pooled_stratum(ssub, paste0(dom, "__", sch), dom, sch, "all")
    if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
  }
}

# (c) Domain x outcome_source and schedule_type x outcome_source
for (dom in c(domains, "all_outcomes_combined")) {
  dsub <- if (dom == "all_outcomes_combined") df else df[df$outcome_domain == dom, ]
  for (src in c("self_reported", "objective")) {
    ssub <- dsub[dsub$outcome_source == src, ]
    r <- fit_pooled_stratum(ssub, paste0(dom, "__source_", src), dom, "all", src)
    if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
  }
}
for (sch in c("hour_reduction", "compressed")) {
  for (src in c("self_reported", "objective")) {
    ssub <- df[df$schedule_type == sch & df$outcome_source == src, ]
    r <- fit_pooled_stratum(ssub, paste0("all_outcomes__", sch, "__", src), "all_outcomes_combined", sch, src)
    if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
  }
}

# (d) Key selection_type / design / follow-up subgroups (for Figure 3)
df$followup_band <- ifelse(df$follow_up_months <= 6, "0_to_6m", "over_6m")
for (grp_col in c("selection_type", "study_design", "followup_band", "pay_maintained")) {
  vals <- sort(unique(na.omit(df[[grp_col]])))
  for (v in vals) {
    ssub <- df[df[[grp_col]] == v, ]
    r <- fit_pooled_stratum(ssub, paste0("subgroup__", grp_col, "_", v), "all_outcomes_combined", "all", v)
    if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
  }
}
# Well-being specific subgroups
wb <- df[df$outcome_domain == "wellbeing_burnout", ]
for (sel in c("opt_in", "policy_mandatory")) {
  r <- fit_pooled_stratum(wb[wb$selection_type == sel, ], paste0("wb_sel__", sel), "wellbeing_burnout", "all", sel)
  if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
}
for (fb in c("0_to_6m", "over_6m")) {
  r <- fit_pooled_stratum(wb[wb$followup_band == fb, ], paste0("wb_fu__", fb), "wellbeing_burnout", "all", fb)
  if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
}
# Compressed 10h vs 12h descriptive split (Amendola 4x10h rows ES18,ES19,ES22 vs 12h rows)
is_10h <- df$es_id %in% c("ES18", "ES19", "ES22")
if (sum(is_10h) >= 2) {
  r10 <- fit_pooled_stratum(df[is_10h, ], "compressed_4x10h_subset", "all_outcomes_combined", "compressed_10h", "mixed")
  if (!is.null(r10)) pooled_rows[[length(pooled_rows) + 1]] <- r10
  r12 <- fit_pooled_stratum(df[df$schedule_type == "compressed" & !is_10h, ], "compressed_12h_subset", "all_outcomes_combined", "compressed_12h", "mixed")
  if (!is.null(r12)) pooled_rows[[length(pooled_rows) + 1]] <- r12
}

# (e) Risk of Bias tier stratified pooled rows (Low_or_Moderate vs Serious_or_Critical)
if ("rob_tier" %in% names(df) && any(!is.na(df$rob_tier))) {
  for (dom in c("wellbeing_burnout", "productivity", "all_outcomes_combined")) {
    dsub <- if (dom == "all_outcomes_combined") df else df[df$outcome_domain == dom, ]
    for (rt in c("Low_or_Moderate", "Serious_or_Critical")) {
      rsub <- dsub[!is.na(dsub$rob_tier) & dsub$rob_tier == rt, ]
      r <- fit_pooled_stratum(rsub, paste0(dom, "__rob_", rt), dom, "all", rt)
      if (!is.null(r)) pooled_rows[[length(pooled_rows) + 1]] <- r
    }
  }
}

pooled_df <- do.call(rbind, pooled_rows)
write.csv(pooled_df, file.path(out_tables, "meta_pooled_results.csv"), row.names = FALSE)

# ---- 2. Moderator & Cross-Level Meta-Regression Tests ----
mod_rows <- list()
mods_to_test <- c(
  "schedule_type", "pay_maintained", "hours_cut_weekly", "follow_up_months",
  "outcome_source", "selection_type", "is_controlled_longitudinal", "rob_tier",
  "oecd_baseline_annual_hours", "eurostat_baseline_weekly_hours"
)

run_mod <- function(sub, dom_label, mod_name, formula_str) {
  vars <- all.vars(as.formula(formula_str))
  msub <- sub
  for (v in vars) {
    if (!(v %in% names(msub))) return(NULL)
    msub <- msub[!is.na(msub[[v]]) & msub[[v]] != "", , drop = FALSE]
  }
  if (nrow(msub) < 5 || length(unique(msub$trial_cluster_id)) < 3) return(NULL)
  for (v in vars) {
    if (length(unique(msub[[v]])) < 2) return(NULL)
  }

  # Null model on exact same rows for pseudo-R2
  fit0 <- tryCatch(
    rma.mv(yi = yi, V = vi, random = ~ 1 | trial_cluster_id / effect_id, data = msub, method = "REML", test = "t"),
    error = function(e) NULL
  )
  mfit <- tryCatch(
    rma.mv(yi = yi, V = vi, mods = as.formula(formula_str), random = ~ 1 | trial_cluster_id / effect_id, data = msub, method = "REML", test = "t"),
    error = function(e) NULL
  )
  if (is.null(mfit)) return(NULL)

  # Grab focal slope (last coefficient for interaction, else 2nd)
  idx <- if (length(mfit$beta) >= 2) length(mfit$beta) else 1
  if (!grepl("\\*", formula_str) && length(mfit$beta) >= 2) idx <- 2

  ct <- tryCatch(coef_test(mfit, vcov = "CR2", cluster = msub$trial_cluster_id), error = function(e) NULL)
  se_cr2 <- if (!is.null(ct) && nrow(ct) >= idx) safe_round(ct$SE[idx]) else NA_real_
  p_cr2 <- if (!is.null(ct) && nrow(ct) >= idx) safe_round(ct$p_Satt[idx], 6) else NA_real_

  r2_pct <- NA_real_
  if (!is.null(fit0) && sum(fit0$sigma2) > 0) {
    r2_pct <- safe_round(max(0, 100 * (sum(fit0$sigma2) - sum(mfit$sigma2)) / sum(fit0$sigma2)), 2)
  }

  # Also report model coefficient label
  coef_lbl <- rownames(mfit$beta)[idx]

  data.frame(
    outcome_domain = dom_label,
    moderator = mod_name,
    focal_term = coef_lbl,
    k_used = nrow(msub),
    n_clusters = length(unique(msub$trial_cluster_id)),
    slope_or_diff = safe_round(mfit$beta[idx]),
    se_reml = safe_round(mfit$se[idx]),
    p_reml = safe_round(mfit$pval[idx], 6),
    se_cr2 = se_cr2,
    p_cr2 = p_cr2,
    qm_stat = safe_round(mfit$QM, 3),
    qm_df = safe_round(mfit$QMdf[1], 1),
    qm_pval = safe_round(mfit$QMp, 6),
    r2_pseudo_pct = r2_pct,
    stringsAsFactors = FALSE
  )
}

for (dom in c("wellbeing_burnout", "productivity", "all_outcomes_combined")) {
  dsub <- if (dom == "all_outcomes_combined") df else df[df$outcome_domain == dom, ]
  for (mn in mods_to_test) {
    r <- run_mod(dsub, dom, mn, paste("~", mn))
    if (!is.null(r)) mod_rows[[length(mod_rows) + 1]] <- r
  }
  # Cross-level interaction: schedule_type * oecd_baseline_annual_hours
  ri <- run_mod(dsub, dom, "schedule_type_x_oecd_hours", "~ schedule_type * oecd_baseline_annual_hours")
  if (!is.null(ri)) mod_rows[[length(mod_rows) + 1]] <- ri
}

if (length(mod_rows) > 0) {
  write.csv(do.call(rbind, mod_rows), file.path(out_tables, "meta_moderator_tests.csv"), row.names = FALSE)
}

# ---- 3. Publication Bias (Multilevel Egger, PET, PEESE, Step-Function Selection Model) ----
bias_rows <- list()
for (dom in c("wellbeing_burnout", "productivity", "all_outcomes_combined")) {
  bsub <- if (dom == "all_outcomes_combined") df else df[df$outcome_domain == dom, ]
  k_es <- nrow(bsub)
  n_cl <- length(unique(bsub$trial_cluster_id))
  if (k_es < 5 || n_cl < 3) next

  egger <- tryCatch(
    rma.mv(yi = yi, V = vi, mods = ~ sei, random = ~ 1 | trial_cluster_id / effect_id, data = bsub, method = "REML", test = "t"),
    error = function(e) NULL
  )
  peese <- tryCatch(
    rma.mv(yi = yi, V = vi, mods = ~ vi, random = ~ 1 | trial_cluster_id / effect_id, data = bsub, method = "REML", test = "t"),
    error = function(e) NULL
  )

  # Cluster-level aggregation for univariate step-function selection model
  agg <- aggregate(
    cbind(yi, vi) ~ trial_cluster_id,
    data = bsub,
    FUN = function(x) mean(x, na.rm = TRUE)
  )
  sel_est <- sel_p <- NA_real_
  if (nrow(agg) >= 5) {
    ufit <- tryCatch(rma(yi = yi, vi = vi, data = agg, method = "REML"), error = function(e) NULL)
    if (!is.null(ufit)) {
      sm <- tryCatch(selmodel(ufit, type = "stepfun", steps = c(0.025)), error = function(e) NULL)
      if (!is.null(sm)) {
        sel_est <- safe_round(sm$beta[1])
        sel_p <- safe_round(sm$pval[1], 6)
      }
    }
  }

  ct_e <- if (!is.null(egger)) tryCatch(coef_test(egger, vcov = "CR2", cluster = bsub$trial_cluster_id), error = function(e) NULL) else NULL
  ct_p <- if (!is.null(peese)) tryCatch(coef_test(peese, vcov = "CR2", cluster = bsub$trial_cluster_id), error = function(e) NULL) else NULL

  bias_rows[[length(bias_rows) + 1]] <- data.frame(
    outcome_domain = dom,
    n_clusters = n_cl,
    k_effect_sizes = k_es,
    egger_slope = if (!is.null(egger)) safe_round(egger$beta[2]) else NA_real_,
    egger_se_reml = if (!is.null(egger)) safe_round(egger$se[2]) else NA_real_,
    egger_p_reml = if (!is.null(egger)) safe_round(egger$pval[2], 6) else NA_real_,
    egger_se_cr2 = if (!is.null(ct_e)) safe_round(ct_e$SE[2]) else NA_real_,
    egger_p_cr2 = if (!is.null(ct_e)) safe_round(ct_e$p_Satt[2], 6) else NA_real_,
    pet_intercept = if (!is.null(egger)) safe_round(egger$beta[1]) else NA_real_,
    pet_p_cr2 = if (!is.null(ct_e)) safe_round(ct_e$p_Satt[1], 6) else NA_real_,
    peese_intercept = if (!is.null(peese)) safe_round(peese$beta[1]) else NA_real_,
    peese_p_cr2 = if (!is.null(ct_p)) safe_round(ct_p$p_Satt[1], 6) else NA_real_,
    selmodel_cluster_g = sel_est,
    selmodel_cluster_p = sel_p,
    stringsAsFactors = FALSE
  )
}

if (length(bias_rows) > 0) {
  write.csv(do.call(rbind, bias_rows), file.path(out_tables, "meta_publication_bias.csv"), row.names = FALSE)
}

# ---- 4. Leave-One-Cluster-Out Sensitivity ----
loo_rows <- list()
loo_targets <- list(
  list(name = "wellbeing_burnout", sub = df[df$outcome_domain == "wellbeing_burnout", ]),
  list(name = "productivity", sub = df[df$outcome_domain == "productivity", ]),
  list(name = "job_satisfaction_retention", sub = df[df$outcome_domain == "job_satisfaction_retention", ]),
  list(name = "wellbeing_hour_reduction", sub = df[df$outcome_domain == "wellbeing_burnout" & df$schedule_type == "hour_reduction", ]),
  list(name = "wellbeing_compressed", sub = df[df$outcome_domain == "wellbeing_burnout" & df$schedule_type == "compressed", ])
)
for (tgt in loo_targets) {
  sub <- tgt$sub
  cls <- unique(sub$trial_cluster_id)
  if (length(cls) < 3) next
  for (cl in cls) {
    lsub <- sub[sub$trial_cluster_id != cl, , drop = FALSE]
    r <- fit_pooled_stratum(lsub, paste0(tgt$name, "_omit_", cl), tgt$name, "loo", cl)
    if (!is.null(r)) {
      loo_rows[[length(loo_rows) + 1]] <- data.frame(
        stratum = tgt$name,
        omitted_cluster_id = cl,
        n_clusters_remaining = r$n_clusters,
        k_remaining = r$k_effect_sizes,
        hedges_g = r$hedges_g,
        ci_lb_reml = r$ci_lb_reml,
        ci_ub_reml = r$ci_ub_reml,
        ci_lb_cr2 = r$ci_lb_cr2,
        ci_ub_cr2 = r$ci_ub_cr2,
        p_reml = r$p_reml,
        p_cr2 = r$p_cr2,
        stringsAsFactors = FALSE
      )
    }
  }
}
if (length(loo_rows) > 0) {
  write.csv(do.call(rbind, loo_rows), file.path(out_tables, "meta_leave_one_out.csv"), row.names = FALSE)
}

# ---- 5. Robustness & Sensitivity Checks ----
sens_rows <- list()
add_sens <- function(check_name, sub, yi_col = "yi", vi_col = "vi") {
  r <- fit_pooled_stratum(sub, check_name, "sensitivity", "all", "all", yi_col = yi_col, vi_col = vi_col)
  if (!is.null(r)) {
    sens_rows[[length(sens_rows) + 1]] <<- data.frame(
      check_name = check_name,
      n_papers = r$n_papers,
      n_clusters = r$n_clusters,
      k_effect_sizes = r$k_effect_sizes,
      hedges_g = r$hedges_g,
      se_reml = r$se_reml,
      ci_lb_reml = r$ci_lb_reml,
      ci_ub_reml = r$ci_ub_reml,
      se_cr2 = r$se_cr2,
      p_cr2 = r$p_cr2,
      i2_total_pct = r$i2_total_pct,
      model_type = r$model_type,
      stringsAsFactors = FALSE
    )
  }
}

# Pre-post correlation r sensitivity on wellbeing_burnout and hour_reduction wellbeing
for (r_tag in c("r30", "r50", "r70")) {
  vi_c <- if (r_tag == "r50") "vi" else paste0("hedges_g_var_", r_tag)
  add_sens(paste0("wb_all_corr_", r_tag), df[df$outcome_domain == "wellbeing_burnout", ], "yi", vi_c)
  add_sens(paste0("wb_hour_reduction_corr_", r_tag), df[df$outcome_domain == "wellbeing_burnout" & df$schedule_type == "hour_reduction", ], "yi", vi_c)
  add_sens(paste0("prod_all_corr_", r_tag), df[df$outcome_domain == "productivity", ], "yi", vi_c)
}

# Design / pay / selection exclusions
add_sens("wb_controlled_longitudinal_only", df[df$outcome_domain == "wellbeing_burnout" & df$is_controlled_longitudinal, ])
add_sens("prod_controlled_longitudinal_only", df[df$outcome_domain == "productivity" & df$is_controlled_longitudinal, ])
add_sens("prod_excl_amendola_overtime", df[df$outcome_domain == "productivity" & df$es_id != "ES22", ])
add_sens("all_pay_maintained_only", df[df$pay_maintained == "yes", ])
add_sens("all_excl_seibt_cross_sectional", df[df$study_id != "Seibt_Kreuzfeld_2023_FPH", ])
add_sens("wb_policy_mandatory_only", df[df$outcome_domain == "wellbeing_burnout" & df$selection_type == "policy_mandatory", ])
add_sens("js_excl_seibt_cross_sectional", df[df$outcome_domain == "job_satisfaction_retention" & df$study_id != "Seibt_Kreuzfeld_2023_FPH", ])
add_sens("hr_pay_maintained_all_domains", df[df$schedule_type == "hour_reduction" & df$pay_maintained == "yes", ])
add_sens("wb_low_mod_rob_only", df[df$outcome_domain == "wellbeing_burnout" & !is.na(df$rob_tier) & df$rob_tier == "Low_or_Moderate", ])
add_sens("prod_low_mod_rob_only", df[df$outcome_domain == "productivity" & !is.na(df$rob_tier) & df$rob_tier == "Low_or_Moderate", ])
add_sens("all_low_mod_rob_only", df[!is.na(df$rob_tier) & df$rob_tier == "Low_or_Moderate", ])

# Cluster-mean aggregated 2-level REML sensitivity
for (dom in c("wellbeing_burnout", "productivity", "all_outcomes_combined")) {
  csub <- if (dom == "all_outcomes_combined") df else df[df$outcome_domain == dom, ]
  agg <- aggregate(cbind(yi, vi) ~ trial_cluster_id, data = csub, FUN = mean)
  fit_c <- tryCatch(rma(yi = yi, vi = vi, data = agg, method = "REML", test = "t"), error = function(e) NULL)
  if (!is.null(fit_c)) {
    sens_rows[[length(sens_rows) + 1]] <- data.frame(
      check_name = paste0("cluster_mean_2level_", dom),
      n_papers = length(unique(csub$study_id)),
      n_clusters = nrow(agg),
      k_effect_sizes = nrow(agg),
      hedges_g = safe_round(fit_c$beta[1]),
      se_reml = safe_round(fit_c$se[1]),
      ci_lb_reml = safe_round(fit_c$ci.lb[1]),
      ci_ub_reml = safe_round(fit_c$ci.ub[1]),
      se_cr2 = NA_real_,
      p_cr2 = safe_round(fit_c$pval[1], 6),
      i2_total_pct = safe_round(fit_c$I2, 2),
      model_type = "cluster_agg_2level_REML",
      stringsAsFactors = FALSE
    )
  }
}

if (length(sens_rows) > 0) {
  write.csv(do.call(rbind, sens_rows), file.path(out_tables, "meta_sensitivity_checks.csv"), row.names = FALSE)
}

message("[DONE] All meta-analysis tables written to ", out_tables)
