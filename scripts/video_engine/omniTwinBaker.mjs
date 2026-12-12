import { execFile, execFileSync, spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { promisify } from "node:util";

import {
  AUDIO_TAIL_ABS_MAX_DB,
  AUDIO_TAIL_ABS_MAX_PEAK_DB,
  AUDIO_TAIL_REL_DELTA_DB,
  AUDIO_TAIL_WINDOW_SEC,
  DEFAULT_TWIN_AVATAR,
  DEFAULT_TWIN_DISPLAY_NAME,
  DEFAULT_TWIN_ID,
  DEFAULT_TWIN_VOICE,
  GENERATED_ASSETS_DIR,
  MAX_OMNI_ATTEMPTS,
  MIN_TRANSCRIPT_COVERAGE,
  MODEL_ARMOR_24_SCRIPTS,
  OMNI_ENGINE_MODEL,
  OMNI_GENERATE_BIN,
  OMNI_PREBAKE_CEILING,
  OMNI_PROMPT_PACING_SHORT,
  OMNI_PROMPT_PACING_TARGET
} from "./assetConfig.mjs";

const execFileAsync = promisify(execFile);

export const NORMALIZER_VERSION = "v5.0-lean-v1";
export const JUDGE_VERSION = "v5.0-lean-v1";

const STOPWORDS = new Set([
  "a", "an", "the", "and", "or", "but", "to", "of", "in", "on", "for", "with", "at", "by", "from", "as",
  "is", "are", "was", "were", "be", "been", "it", "its", "this", "that", "these", "those", "we", "our",
  "you", "your", "into", "over", "under", "through", "up", "down", "now", "here", "lets", "let", "so", "can"
]);

const ONES = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9,
  ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16,
  seventeen: 17, eighteen: 18, nineteen: 19
};

const TENS = {
  twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90
};

const SCALES = {
  hundred: 100,
  thousand: 1000,
  million: 1000000,
  billion: 1000000000
};

const ORD_ONES_MAP = {
  1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh",
  8: "eighth", 9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth", 13: "thirteenth",
  14: "fourteenth", 15: "fifteenth", 16: "sixteenth", 17: "seventeenth", 18: "eighteenth",
  19: "nineteenth"
};

const ORD_TENS_STEM = {
  2: "twent", 3: "thirt", 4: "fort", 5: "fift", 6: "sixt", 7: "sevent", 8: "eight", 9: "ninet"
};

const ORD_ONES_SET = new Set(Object.values(ORD_ONES_MAP));

const UNAMBIGUOUS_PHRASE_ALIASES = [
  [/\bg\s+c\s+p\b/g, "gcp", "g c p->gcp"],
  [/\ba\s+p\s+i\b/g, "api", "a p i->api"],
  [/\bfast\s+api\b/g, "fastapi", "fast api->fastapi"],
  [/\balloy\s+d\s+b\b/g, "alloydb", "alloy d b->alloydb"],
  [/\balloy\s+db\b/g, "alloydb", "alloy db->alloydb"],
  [/\bg\s+visor\b/g, "gvisor", "g visor->gvisor"],
  [/\bfin\s+ops\b/g, "finops", "fin ops->finops"],
  [/\bh\s+s\s+m\b/g, "hsm", "h s m->hsm"],
  [/\bh\s+t\s+t\s+p\b/g, "http", "h t t p->http"],
  [/\bterraform\s+in\s+it\b/g, "terraform init", "terraform in it->terraform init"],
  [/\bcashed\s+input\b/g, "cached input", "cashed input->cached input"],
  [/\bo\s+auth\b/g, "oauth", "o auth->oauth"],
  [/\bs\s+q\s+l\b/g, "sql", "s q l->sql"],
  [/\bd\s+l\s+p\b/g, "dlp", "d l p->dlp"],
  [/\ba\s+d\s+k\b/g, "adk", "a d k->adk"],
  [/\bm\s+c\s+p\b/g, "mcp", "m c p->mcp"]
];

const UNAMBIGUOUS_WORD_ALIASES = {
  sequel: "sql",
  sas: "saas",
  oath: "oauth"
};

const KMB_CONTEXT_WORDS = new Set([
  "dollars", "dollar", "revenue", "sales", "arr", "mrr", "spend", "cost", "costs", "savings",
  "budget", "pipeline", "value", "units", "events", "rows", "records", "users", "seats",
  "queries", "requests", "tokens", "transactions", "volume", "prompts", "usd", "eur", "gbp",
  "thousand", "million", "billion"
]);

function numToOrdinalWords(n) {
  if (n >= 1 && n <= 19) return [ORD_ONES_MAP[n]];
  if (n >= 20 && n <= 99) {
    const t = Math.floor(n / 10);
    const r = n % 10;
    const tWord = Object.keys(TENS).find(k => TENS[k] === t * 10);
    if (r === 0) return [`${ORD_TENS_STEM[t]}ieth`];
    return [tWord, ORD_ONES_MAP[r]];
  }
  if (n === 100) return ["hundredth"];
  return [`${n}th`];
}

function fmtNum(val) {
  if (Math.abs(val - Math.round(val)) < 1e-6) return String(Math.round(val));
  return val.toFixed(6).replace(/0+$/, "").replace(/\.$/, "");
}

function parseSpokenAndScaleTokens(tokens) {
  const out = [];
  let i = 0;
  const n = tokens.length;

  while (i < n) {
    const tok = tokens[i];

    // Case 1: digit token followed by scale word ("6.41 million")
    if (/^\d+(?:\.\d+)?$/.test(tok) && i + 1 < n && (tokens[i + 1] === "thousand" || tokens[i + 1] === "million" || tokens[i + 1] === "billion")) {
      const val = parseFloat(tok) * SCALES[tokens[i + 1]];
      out.push(fmtNum(val));
      i += 2;
      continue;
    }

    // Case 2: Spoken year 2000..2099 ("twenty twenty six" -> "2026")
    if (tok === "twenty" && i + 1 < n && (tokens[i + 1] in TENS || tokens[i + 1] in ONES)) {
      const nxt = tokens[i + 1];
      if (nxt in TENS) {
        let yr = 2000 + TENS[nxt];
        let step = 2;
        if (i + 2 < n && tokens[i + 2] in ONES && ONES[tokens[i + 2]] < 10) {
          yr += ONES[tokens[i + 2]];
          step = 3;
        }
        if (i + step >= n || !(tokens[i + step] in SCALES || tokens[i + step] === "point")) {
          out.push(String(yr));
          i += step;
          continue;
        }
      } else if (ONES[nxt] >= 10 && ONES[nxt] <= 19) {
        const yr = 2000 + ONES[nxt];
        if (i + 2 >= n || !(tokens[i + 2] in SCALES || tokens[i + 2] === "point")) {
          out.push(String(yr));
          i += 2;
          continue;
        }
      }
    }

    // Guard ordinal tens+ones ("twenty first", "thirty second") so they don't collapse into "20 first"
    if (tok in TENS && i + 1 < n && ORD_ONES_SET.has(tokens[i + 1])) {
      out.push(tok, tokens[i + 1]);
      i += 2;
      continue;
    }

    // Case 3: Spoken number sequence
    if (tok in ONES || tok in TENS || ((tok === "hundred" || tok === "thousand" || tok === "million" || tok === "billion") && false)) {
      let j = i;
      let total = 0;
      let current = 0;
      let hasNum = false;

      while (j < n) {
        const w = tokens[j];
        if (w in ONES) {
          current += ONES[w];
          hasNum = true;
          j++;
        } else if (w in TENS) {
          if (j + 1 < n && ORD_ONES_SET.has(tokens[j + 1])) break;
          current += TENS[w];
          hasNum = true;
          j++;
        } else if (w === "hundred") {
          current = (current || 1) * 100;
          hasNum = true;
          j++;
        } else if (w === "thousand" || w === "million" || w === "billion") {
          total += (current || 1) * SCALES[w];
          current = 0;
          hasNum = true;
          j++;
        } else if (w === "and" && j + 1 < n && (tokens[j + 1] in ONES || tokens[j + 1] in TENS)) {
          j++;
        } else {
          break;
        }
      }

      if (hasNum) {
        let val = total + current;
        let isDecimal = false;
        let decDigits = "";
        if (j < n && tokens[j] === "point" && j + 1 < n) {
          let k = j + 1;
          while (k < n && (tokens[k] in ONES || /^\d+$/.test(tokens[k]))) {
            if (tokens[k] in ONES && ONES[tokens[k]] < 10) {
              decDigits += String(ONES[tokens[k]]);
              k++;
            } else if (/^\d+$/.test(tokens[k])) {
              decDigits += tokens[k];
              k++;
            } else {
              break;
            }
          }
          if (decDigits.length > 0) {
            isDecimal = true;
            val = parseFloat(`${val}.${decDigits}`);
            j = k;
            if (j < n && (tokens[j] === "thousand" || tokens[j] === "million" || tokens[j] === "billion")) {
              val *= SCALES[tokens[j]];
              isDecimal = Math.abs(val - Math.round(val)) >= 1e-6;
              j++;
            }
          }
        }
        if (isDecimal && decDigits === "0" && Math.abs(val - Math.round(val)) < 1e-6) {
          out.push(`${Math.round(val)}.0`);
        } else {
          out.push(fmtNum(val));
        }
        i = j;
        continue;
      }
    }

    out.push(tok);
    i++;
  }

  return out;
}

export function normalizeCanonical(rawText) {
  let s = String(rawText || "").toLowerCase();
  const aliasesApplied = [];

  s = s.replace(/[’']/g, "'");
  s = s.replace(/([a-z])'s\b/g, "$1s");
  s = s.replace(/'/g, "");

  // Currency expansion ($735.3K -> 735300 dollars, $6.41M -> 6410000 dollars)
  s = s.replace(/\$(\d[\d,]*(?:\.\d+)?)\s*(k|m|b|thousand|million|billion)?\b/gi, (_m, numRaw, scaleRaw) => {
    let val = parseFloat(String(numRaw).replace(/,/g, ""));
    const sc = (scaleRaw || "").toLowerCase();
    if (sc === "k" || sc === "thousand") val *= 1e3;
    else if (sc === "m" || sc === "million") val *= 1e6;
    else if (sc === "b" || sc === "billion") val *= 1e9;
    return ` ${fmtNum(val)} dollars `;
  });

  // Percent expansion
  s = s.replace(/(\d+(?:\.\d+)?)%/g, " $1 percent ");

  // Strip thousands commas inside numbers
  s = s.replace(/(?<=\d),(?=\d{3}\b)/g, "");

  // Replace hyphens/slashes with spaces; preserve dots only inside decimals
  s = s.replace(/[-/—–]/g, " ");
  s = s.replace(/[^a-z0-9.\s]/g, " ");
  s = s.replace(/(?<!\d)\.|\.(?!\d)/g, " ");

  for (const [re, rep, label] of UNAMBIGUOUS_PHRASE_ALIASES) {
    if (re.test(s)) {
      aliasesApplied.push(label);
      re.lastIndex = 0;
      s = s.replace(re, rep);
    }
  }

  const rawToks = s.split(/\s+/).filter(Boolean);
  const preToks = [];
  for (const t of rawToks) {
    const ordMatch = /^(\d{1,3})(st|nd|rd|th)$/.exec(t);
    if (ordMatch) {
      preToks.push(...numToOrdinalWords(parseInt(ordMatch[1], 10)));
      continue;
    }
    if (UNAMBIGUOUS_WORD_ALIASES[t]) {
      aliasesApplied.push(`${t}->${UNAMBIGUOUS_WORD_ALIASES[t]}`);
      preToks.push(UNAMBIGUOUS_WORD_ALIASES[t]);
    } else {
      preToks.push(t);
    }
  }

  // Context-scoped bare K/M/B expansion (only within +-3 tokens of financial/quantity context word)
  const kmbToks = [];
  for (let idx = 0; idx < preToks.length; idx++) {
    const t = preToks[idx];
    const m = /^(\d+(?:\.\d+)?)([kmb])$/.exec(t);
    if (m) {
      const lo = Math.max(0, idx - 3);
      const hi = Math.min(preToks.length, idx + 4);
      let hasCtx = false;
      for (let w = lo; w < hi; w++) {
        if (w !== idx && KMB_CONTEXT_WORDS.has(preToks[w])) {
          hasCtx = true;
          break;
        }
      }
      if (hasCtx) {
        let val = parseFloat(m[1]);
        const unit = m[2];
        if (unit === "k") val *= 1e3;
        else if (unit === "m") val *= 1e6;
        else if (unit === "b") val *= 1e9;
        kmbToks.push(fmtNum(val));
        continue;
      }
    }
    kmbToks.push(t);
  }

  const finalToks = parseSpokenAndScaleTokens(kmbToks);
  const numbers = finalToks.filter(t => /^\d+(?:\.\d+)?$/.test(t));

  return {
    text: finalToks.join(" "),
    tokens: finalToks,
    numbers,
    aliasesApplied
  };
}

function alignCompounds(sToks, tToks) {
  const sSet = new Set(sToks);
  const joinAgainst = (toks, refSet) => {
    const out = [];
    let i = 0;
    while (i < toks.length) {
      if (
        i + 1 < toks.length &&
        /^[a-z]+$/.test(toks[i]) &&
        /^[a-z]+$/.test(toks[i + 1]) &&
        refSet.has(toks[i] + toks[i + 1])
      ) {
        out.push(toks[i] + toks[i + 1]);
        i += 2;
      } else {
        out.push(toks[i]);
        i++;
      }
    }
    return out;
  };
  const tJoined = joinAgainst(tToks, sSet);
  const tSet = new Set(tJoined);
  const sJoined = joinAgainst(sToks, tSet);
  return [sJoined, tJoined];
}

function lightStem(w) {
  if (/^\d/.test(w) || w.length <= 4) return w;
  if (w.endsWith("ies") && w.length > 5) return `${w.slice(0, -3)}y`;
  if (w.endsWith("ing") && w.length > 6) return w.slice(0, -3);
  if (w.endsWith("ed") && w.length > 5) return w.slice(0, -2);
  if (w.endsWith("es") && w.length > 5) return w.slice(0, -2);
  if (w.endsWith("s") && !w.endsWith("ss") && w.length > 4) return w.slice(0, -1);
  return w;
}

function editDistance(a, b) {
  if (a === b) return 0;
  const dp = Array.from({ length: b.length + 1 }, (_, idx) => idx);
  for (let i = 1; i <= a.length; i++) {
    let prev = dp[0];
    dp[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const tmp = dp[j];
      dp[j] = a[i - 1] === b[j - 1] ? prev : 1 + Math.min(prev, dp[j], dp[j - 1]);
      prev = tmp;
    }
  }
  return dp[b.length];
}

function findEchoNgrams(sToks, tToks, n) {
  const sCounts = new Map();
  for (let i = 0; i <= sToks.length - n; i++) {
    const ng = sToks.slice(i, i + n).join(" ");
    sCounts.set(ng, (sCounts.get(ng) || 0) + 1);
  }
  const tCounts = new Map();
  for (let i = 0; i <= tToks.length - n; i++) {
    const slice = tToks.slice(i, i + n);
    if (slice.every(w => /^\d+(?:\.\d+)?$/.test(w))) continue;
    const ng = slice.join(" ");
    tCounts.set(ng, (tCounts.get(ng) || 0) + 1);
  }
  const echoes = [];
  for (const [ng, cnt] of tCounts.entries()) {
    if (cnt >= 2 && cnt > (sCounts.get(ng) || 0)) {
      echoes.push(`${ng}(x${cnt})`);
    }
  }
  return echoes;
}

export function judgeShotTranscript(expectedScript, rawTranscript, { tailQuietPass = true } = {}) {
  const normS = normalizeCanonical(expectedScript);
  const normT = normalizeCanonical(rawTranscript);
  const aliasesApplied = [...new Set([...normS.aliasesApplied, ...normT.aliasesApplied])];

  if (normT.tokens.length === 0) {
    return {
      pass: false,
      coverage: 0,
      classification: "speech_defect",
      issues: ["qa_unavailable"],
      artifacts: [],
      aliasesApplied,
      canonicalScript: normS.text,
      canonicalTranscript: normT.text,
      judgeVersion: JUDGE_VERSION,
      normalizerVersion: NORMALIZER_VERSION
    };
  }

  const [sToks, tToks] = alignCompounds(normS.tokens, normT.tokens);
  const issues = [];
  const artifacts = [];

  if (!tailQuietPass) {
    issues.push("audio_tail_clipped");
  }

  // Gate 1: Strict 100% numeric multiset equivalence
  const sNums = [...normS.numbers].sort();
  const tNums = [...normT.numbers].sort();
  if (sNums.length !== tNums.length || sNums.some((v, idx) => v !== tNums[idx])) {
    issues.push(`numeric_mismatch:expected=${JSON.stringify(sNums)},got=${JSON.stringify(tNums)}`);
  }

  // Gate 2: Content-word coverage (exact or light non-numeric inflection)
  const sContent = sToks.filter(w => !STOPWORDS.has(w) && (w.length > 1 || /^\d/.test(w)));
  const tExactSet = new Set(tToks);
  const tStemSet = new Set(tToks.map(lightStem));
  let matchedCount = 0;
  const unmatchedScriptWords = [];
  const matchedTranscriptTokens = new Set();

  for (const w of sContent) {
    if (tExactSet.has(w)) {
      matchedCount++;
      matchedTranscriptTokens.add(w);
    } else if (!/^\d/.test(w) && tStemSet.has(lightStem(w))) {
      matchedCount++;
      const sw = lightStem(w);
      for (const tw of tToks) {
        if (lightStem(tw) === sw) matchedTranscriptTokens.add(tw);
      }
    } else {
      unmatchedScriptWords.push(w);
    }
  }

  const coverage = sContent.length > 0 ? matchedCount / sContent.length : 1.0;
  if (coverage < MIN_TRANSCRIPT_COVERAGE) {
    issues.push(`low_coverage:${coverage.toFixed(3)}`);
  }

  // Gate 3: Tail completeness (last 2 content words in final max(5, ceil(35%)) of transcript)
  const tailExpect = sContent.slice(-2);
  const tailWindow = tToks.slice(-Math.max(5, Math.ceil(tToks.length * 0.35)));
  const tailExact = new Set(tailWindow);
  const tailStems = new Set(tailWindow.map(lightStem));
  const missingTail = [];

  for (const w of tailExpect) {
    if (tailExact.has(w) || (!/^\d/.test(w) && tailStems.has(lightStem(w)))) {
      continue;
    }
    const residualCandidates = tailWindow.filter(tw => !matchedTranscriptTokens.has(tw) && !STOPWORDS.has(tw));
    let phoneticHit = null;
    if (tailQuietPass && !/^\d/.test(w) && w.length >= 4) {
      for (const tw of residualCandidates) {
        if (!/^\d/.test(tw) && editDistance(w, tw) <= 2) {
          phoneticHit = tw;
          break;
        }
      }
    }
    if (phoneticHit) {
      artifacts.push(`tail_phonetic:${w}~${phoneticHit}`);
    } else {
      missingTail.push(w);
    }
  }

  if (missingTail.length > 0) {
    issues.push(`tail_truncated:${JSON.stringify(missingTail)}`);
  }

  // Gate 4: Stutter + 2-/3-gram echo + length ratio
  const stutters = [];
  for (let i = 1; i < tToks.length; i++) {
    if (tToks[i] === tToks[i - 1] && tToks[i].length > 2) {
      stutters.push(tToks[i]);
    }
  }
  if (stutters.length > 0) {
    issues.push(`stutter:${JSON.stringify(stutters)}`);
  }

  const echo2 = findEchoNgrams(sToks, tToks, 2);
  const echo3 = findEchoNgrams(sToks, tToks, 3);
  if (echo2.length > 0 || echo3.length > 0) {
    const mergedEcho = [...echo3, ...echo2].slice(0, 3);
    issues.push(`ngram_echo:${JSON.stringify(mergedEcho)}`);
  }

  if (tToks.length > sToks.length * 1.35) {
    issues.push(`repetition_len:${tToks.length}/${sToks.length}`);
  }

  for (const w of unmatchedScriptWords) {
    if (!/^\d/.test(w) && w.length >= 4) {
      for (const tw of tToks) {
        if (!matchedTranscriptTokens.has(tw) && !/^\d/.test(tw) && editDistance(w, tw) <= 2) {
          artifacts.push(`body_phonetic:${w}~${tw}`);
          break;
        }
      }
    }
  }

  const pass = issues.length === 0;
  const classification = !pass
    ? "speech_defect"
    : artifacts.length > 0 || unmatchedScriptWords.length > 0
      ? "transcription_artifact"
      : "exact_pass";

  return {
    pass,
    coverage: Number(coverage.toFixed(4)),
    classification,
    issues,
    artifacts,
    aliasesApplied,
    canonicalScript: sToks.join(" "),
    canonicalTranscript: tToks.join(" "),
    judgeVersion: JUDGE_VERSION,
    normalizerVersion: NORMALIZER_VERSION
  };
}

export function validateScriptPrebakeCeiling(
  scriptText,
  { shortClip = false, strictNewBeatTarget = false, warnOnNearCap = false } = {}
) {
  const clean = String(scriptText || "").replace(/\s+/g, " ").trim();
  const words = clean ? clean.split(" ") : [];
  const wordCount = words.length;
  const charCount = clean.length;
  const maxWords = shortClip
    ? OMNI_PREBAKE_CEILING.shortMaxWords
    : strictNewBeatTarget
      ? OMNI_PREBAKE_CEILING.warnWords
      : OMNI_PREBAKE_CEILING.maxWords;
  const maxChars = shortClip
    ? OMNI_PREBAKE_CEILING.shortMaxChars
    : strictNewBeatTarget
      ? OMNI_PREBAKE_CEILING.warnChars
      : OMNI_PREBAKE_CEILING.maxChars;

  if (wordCount > maxWords || charCount > maxChars) {
    throw new Error(
      `Script exceeds pre-bake ceiling (${wordCount}w/${charCount}c > max ${maxWords}w/${maxChars}c for ${shortClip ? OMNI_PROMPT_PACING_SHORT : OMNI_PROMPT_PACING_TARGET}): "${clean}"`
    );
  }
  const nearCapWarning =
    !shortClip &&
    warnOnNearCap &&
    (wordCount > OMNI_PREBAKE_CEILING.warnWords || charCount > OMNI_PREBAKE_CEILING.warnChars)
      ? `Script (${wordCount}w/${charCount}c) exceeds recommended ${OMNI_PREBAKE_CEILING.warnWords}w/${OMNI_PREBAKE_CEILING.warnChars}c target for newly authored beats.`
      : null;

  return { ok: true, wordCount, charCount, maxWords, maxChars, nearCapWarning };
}

export function buildOmniPrompt(
  scriptText,
  {
    shortClip = false,
    retryRound = 1,
    lastIssues = [],
    expressiveMode = false,
    expressionCue = "",
    hasFirstFrame = false
  } = {}
) {
  const cleanScript = String(scriptText || "").replace(/\s+/g, " ").trim();
  validateScriptPrebakeCeiling(cleanScript, { shortClip });
  const pacingClause = shortClip
    ? `Finish speaking calmly ${OMNI_PROMPT_PACING_SHORT} and hold natural eye contact cleanly through the end of the clip.`
    : `Articulate every word clearly at a brisk natural pace so the final word finishes ${OMNI_PROMPT_PACING_TARGET}, say the line once only without repeating any phrase, and hold natural eye contact silently through the cut.`;
  let retryRemediation = "";
  if (retryRound >= 2 && Array.isArray(lastIssues) && lastIssues.length > 0) {
    const joined = lastIssues.join(" ");
    const hints = [];
    if (/tail_not_quiet/i.test(joined)) {
      hints.push("finish the final word before t=7.0s and remain completely silent with closed lips from t=7.2s through t=10.0s");
    }
    if (/low_coverage|stutter|ngram_echo|repetition_len/i.test(joined)) {
      hints.push("enunciate every technical compound noun, hyphenated term, and number crisply before t=7.8s without slurring, skipping, or repeating any phrase");
    }
    if (hints.length > 0) {
      retryRemediation = ` CRITICAL RETRY DIRECTIVE (attempt ${retryRound}): ${hints.join("; ")}.`;
    }
  }
  if (expressiveMode) {
    const cue = String(expressionCue || "").trim() ||
      "Warm genuine smile, bright engaged eyes, natural eyebrow inflection, relaxed subtle head nods, and approachable conversational energy — never stiff, flat, or teleprompter-like.";
    const frameBlock = hasFirstFrame
      ? `Seamless continuation of the exact same live video call starting directly from <FIRST_FRAME>. ` +
        `BACKGROUND & FRAMING LOCK: Strictly maintain the exact same presenter (<IMAGE_REF_0>), attire, lighting, camera distance, and soft-focus modern glass office background from <FIRST_FRAME> with zero background swapping, zero zoom jumps, and zero lighting shifts. No slides, screens, or UI overlays. `
      : `Natural webcam medium close-up of a warm, enthusiastic principal cloud architect (<IMAGE_REF_0>) speaking live on a video call in a softly lit modern glass office studio with warm neutral daylight and subtle soft-focus depth behind them. ` +
        `Clean soft-focus studio background ONLY — no slides, no screens, no UI overlays, no text. `;
    const expPacing = shortClip
      ? `Begin speaking smoothly right at t=0.2s in one continuous natural breath without awkward mid-sentence gaps (<0.15s across commas), deliver the final word cleanly before t=6.6s without stretching the last vowel, say the line once only, and settle into a calm, warm closed-mouth smile holding eye contact through the end.`
      : `Begin speaking smoothly right at t=0.2s in one continuous natural breath flowing straight through commas (<0.15s between clauses) without mid-sentence stalls, deliver the final word cleanly before t=7.8s without dragging the last vowel, say the line once only without repeating any phrase, and settle into a calm, warm closed-mouth smile holding eye contact through the end.`;
    return (
      frameBlock +
      `ACTING & FACIAL EXPRESSIONS: ${cue} Natural subtle hand/shoulder motion and lively eye engagement, never frozen or robotic. ` +
      `VOICE & PROSODY: Use <AUDIO_REF_0> strictly as the speaker's vocal identity reference (timbre, accent, vocal weight, and natural F0 pitch register so the voice matches seamlessly across clips). Do NOT copy slow or flat monotone pacing; speak with warm, lively, conversational keynote energy, natural pitch inflection and emphasis on key concepts, smooth connected speech with contractions, and steady subtle indoor room tone underneath. ` +
      `PACING: ${expPacing} ` +
      `Spoken dialogue: "${cleanScript}"` +
      retryRemediation
    );
  }
  return (
    `Medium close-up webcam portrait of keynote presenter (<IMAGE_REF_0>) centered squarely in frame looking directly into the camera in a bright modern glass office studio. ` +
    `Clean soft-focus glass office background ONLY — no screen-share, no slides, no dashboard, no picture-in-picture, no UI chrome. ` +
    `Immediate speech at t=0.0s (speaker is already framed in shot): ` +
    `Speak in the natural voice timbre of <AUDIO_REF_0>. ` +
    `Speaking directly: "${cleanScript}" ` +
    pacingClause +
    retryRemediation
  );
}

function sha256File(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return "";
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

export function computeOmniCacheKey({
  engine = OMNI_ENGINE_MODEL,
  fullPrompt,
  trimmedVoiceSha256,
  avatarSha256,
  firstFrameSha256 = "",
  generateFlags = ["-prod", "-timeout=120s"]
}) {
  return crypto
    .createHash("sha256")
    .update(
      JSON.stringify({
        engine,
        fullPrompt,
        trimmedVoiceSha256,
        avatarSha256,
        ...(firstFrameSha256 ? { firstFrameSha256 } : {}),
        generateFlags
      })
    )
    .digest("hex");
}

export function measureVolumeWindowSync(mp4Path, ssSec = null, durSec = null) {
  const args = ["-hide_banner", "-nostats"];
  if (ssSec !== null && ssSec > 0) {
    args.push("-ss", Number(ssSec).toFixed(3));
  }
  if (durSec !== null && durSec > 0) {
    args.push("-t", Number(durSec).toFixed(3));
  }
  args.push("-i", mp4Path, "-af", "volumedetect", "-f", "null", "-");
  const res = spawnSync("ffmpeg", args, {
    encoding: "utf8",
    timeout: 15000
  });
  const combined = `${res.stderr || ""}\n${res.stdout || ""}`;
  const meanMatch = /mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB/.exec(combined);
  const maxMatch = /max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB/.exec(combined);
  return {
    meanDb: meanMatch ? parseFloat(meanMatch[1]) : -91.0,
    maxDb: maxMatch ? parseFloat(maxMatch[1]) : -91.0
  };
}

function measureVolumeMeanDbSync(mp4Path, ssSec = null) {
  return measureVolumeWindowSync(mp4Path, ssSec, null).meanDb;
}

export function probeMp4HealthSync(mp4Path) {
  if (!mp4Path || !fs.existsSync(mp4Path)) {
    return { isNativePureBundle: false, tailQuietPass: false, error: "File does not exist" };
  }
  const bytes = fs.statSync(mp4Path).size;
  if (bytes < 50000) {
    return { isNativePureBundle: false, tailQuietPass: false, bytes, error: "File too small (<50KB)" };
  }
  let info;
  try {
    const out = execFileSync(
      "ffprobe",
      ["-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,sample_rate", "-of", "json", mp4Path],
      { encoding: "utf8", timeout: 15000 }
    );
    info = JSON.parse(out);
  } catch (err) {
    return { isNativePureBundle: false, tailQuietPass: false, bytes, error: `ffprobe failed: ${err.message}` };
  }
  const streams = info.streams || [];
  const v = streams.find(s => s.codec_type === "video");
  const a = streams.find(s => s.codec_type === "audio");
  const durationSec = Number(parseFloat(info.format?.duration || "0").toFixed(2));
  const width = Number(v?.width || 0);
  const height = Number(v?.height || 0);
  const isNativePureBundle = Boolean(v && a && durationSec >= 3.0 && width >= 320 && height >= 180);

  const fullVol = measureVolumeWindowSync(mp4Path, null, null);
  const fullMeanDb = fullVol.meanDb;
  const tailStart = Math.max(0, durationSec - AUDIO_TAIL_WINDOW_SEC);
  const tailVol = measureVolumeWindowSync(mp4Path, tailStart, null);
  const tail25MeanDb = tailVol.meanDb;
  const tail25MaxDb = tailVol.maxDb;
  const relDeltaDb = Number((tail25MeanDb - fullMeanDb).toFixed(2));
  const tailQuietPass =
    tail25MeanDb <= fullMeanDb + AUDIO_TAIL_REL_DELTA_DB &&
    tail25MeanDb <= AUDIO_TAIL_ABS_MAX_DB &&
    tail25MaxDb <= AUDIO_TAIL_ABS_MAX_PEAK_DB;

  return {
    bytes,
    durationSec,
    width,
    height,
    videoCodec: v?.codec_name || "",
    audioCodec: a?.codec_name || "",
    sampleRate: Number(a?.sample_rate || 0),
    isNativePureBundle,
    fullMeanDb: Number(fullMeanDb.toFixed(2)),
    tail25MeanDb: Number(tail25MeanDb.toFixed(2)),
    tail25MaxDb: Number(tail25MaxDb.toFixed(2)),
    relDeltaDb,
    tailQuietPass
  };
}

export async function probeMp4Health(mp4Path) {
  return probeMp4HealthSync(mp4Path);
}

export function checkPureOmni12Readiness({
  avatarPath = DEFAULT_TWIN_AVATAR,
  voicePath = DEFAULT_TWIN_VOICE
} = {}) {
  const binExists = fs.existsSync(OMNI_GENERATE_BIN);
  const avatarExists = fs.existsSync(avatarPath);
  const voiceExists = fs.existsSync(voicePath);
  return {
    ok: binExists && avatarExists && voiceExists,
    engine: OMNI_ENGINE_MODEL,
    generateBinary: OMNI_GENERATE_BIN,
    binExists,
    avatarPath,
    avatarExists,
    voicePath,
    voiceExists
  };
}

export function synthesizeConversationalScript(rawOrSlide, slideTitleOrIdx = "") {
  const isObj = rawOrSlide && typeof rawOrSlide === "object";
  const slideTitle = isObj
    ? String(rawOrSlide.title || rawOrSlide.shortLabel || (typeof slideTitleOrIdx === "number" ? `Slide ${slideTitleOrIdx + 1}` : slideTitleOrIdx || ""))
    : String(slideTitleOrIdx || "");
  const rawNarration = isObj
    ? rawOrSlide.spokenScript || rawOrSlide.narration || rawOrSlide.note || rawOrSlide.notes || ""
    : rawOrSlide;
  const raw = String(rawNarration || "").replace(/\s+/g, " ").trim();
  if (!raw) {
    return `Here we examine ${slideTitle || "this architecture stage"} and its live runtime controls.`;
  }
  const sentences = raw
    .split(/(?<=[.!?])\s+/)
    .map(s => s.trim())
    .filter(Boolean);
  let candidate = sentences[0] || raw;
  const words = candidate.split(/\s+/);
  if (words.length > OMNI_PREBAKE_CEILING.warnWords) {
    candidate = `${words.slice(0, OMNI_PREBAKE_CEILING.warnWords).join(" ").replace(/[,:;]+$/, "")}.`;
  }
  if (candidate.length > OMNI_PREBAKE_CEILING.warnChars) {
    const trimmedWords = [];
    for (const w of candidate.split(/\s+/)) {
      if ([...trimmedWords, w].join(" ").length > OMNI_PREBAKE_CEILING.warnChars - 1) break;
      trimmedWords.push(w);
    }
    candidate = `${trimmedWords.join(" ").replace(/[,:;]+$/, "")}.`;
  }
  return candidate;
}

export async function getVertexAccessToken() {
  const { stdout } = await execFileAsync("gcloud", ["auth", "print-access-token"], {
    encoding: "utf8",
    timeout: 15000
  });
  return stdout.trim();
}

export async function transcribeMp4WithVertex(mp4Path, { project = "ramp-portal-dev", token = "" } = {}) {
  const authToken = token || (await getVertexAccessToken().catch(() => ""));
  if (!authToken) return "";
  const audioWav = `${mp4Path}.qa_16k.wav`;
  try {
    await execFileAsync(
      "ffmpeg",
      ["-y", "-hide_banner", "-loglevel", "error", "-i", mp4Path, "-vn", "-ac", "1", "-ar", "16000", audioWav],
      { timeout: 15000 }
    );
    const b64 = fs.readFileSync(audioWav).toString("base64");
    const payload = JSON.stringify({
      contents: [
        {
          role: "user",
          parts: [
            { inlineData: { mimeType: "audio/wav", data: b64 } },
            {
              text: "Transcribe the speech in this clip VERBATIM as plain text on one line. Include every stutter or repetition exactly as spoken. Output only the transcript."
            }
          ]
        }
      ],
      generationConfig: { temperature: 0, thinkingConfig: { thinkingLevel: "LOW" } }
    });
    const endpoints = [
      `https://aiplatform.googleapis.com/v1/projects/${project}/locations/global/publishers/google/models/gemini-3-flash-preview:generateContent`,
      `https://us-central1-aiplatform.googleapis.com/v1/projects/${project}/locations/us-central1/publishers/google/models/gemini-2.5-flash:generateContent`
    ];
    for (let attempt = 0; attempt < 4; attempt++) {
      const url = endpoints[attempt < 2 ? 0 : 1];
      const curTok = attempt === 0 ? authToken : (await getVertexAccessToken().catch(() => authToken));
      try {
        const resp = await fetch(url, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${curTok}`,
            "Content-Type": "application/json"
          },
          body: payload,
          signal: AbortSignal.timeout(45000)
        });
        if (resp.ok) {
          const data = await resp.json();
          const txt = data?.candidates?.[0]?.content?.parts?.filter(p => !p.thought).map(p => p.text || "").join(" ").trim() || "";
          if (txt) return txt;
        }
      } catch {}
      await new Promise(r => setTimeout(r, 3000 * (attempt + 1)));
    }
    return "";
  } catch {
    return "";
  } finally {
    try {
      fs.rmSync(audioWav, { force: true });
    } catch {}
  }
}

export async function prepareOmniRefs({
  twinId = DEFAULT_TWIN_ID,
  avatarPath = DEFAULT_TWIN_AVATAR,
  voicePath = DEFAULT_TWIN_VOICE
} = {}) {
  const tmpFace = `/tmp/lean_v1_omni_face_${twinId}.jpg`;
  const tmpVoice = `/tmp/lean_v1_omni_voice_${twinId}.wav`;
  fs.copyFileSync(avatarPath, tmpFace);
  try {
    await execFileAsync(
      "ffmpeg",
      ["-y", "-hide_banner", "-loglevel", "error", "-ss", "3.20", "-to", "8.35", "-i", voicePath, "-ar", "24000", "-ac", "1", tmpVoice],
      { timeout: 15000 }
    );
  } catch {
    fs.copyFileSync(voicePath, tmpVoice);
  }
  return {
    tmpFace,
    tmpVoice,
    avatarSha256: sha256File(tmpFace),
    trimmedVoiceSha256: sha256File(tmpVoice)
  };
}

export function rejudgeExistingQaRecord(mp4OrQaPath, maybeQaPath) {
  let mp4Path = mp4OrQaPath;
  let qaPath = maybeQaPath;
  if ((!qaPath || typeof qaPath === "object") && String(mp4OrQaPath).endsWith(".qa.json")) {
    qaPath = mp4OrQaPath;
    mp4Path = String(mp4OrQaPath).replace(/\.qa\.json$/, "");
  }
  const prev = JSON.parse(fs.readFileSync(qaPath, "utf8"));
  const probe = probeMp4HealthSync(mp4Path);
  const verdict = judgeShotTranscript(prev.script || "", prev.transcript || "", {
    tailQuietPass: probe.tailQuietPass
  });
  const pass = Boolean(probe.isNativePureBundle && probe.tailQuietPass && verdict.pass);
  const updated = {
    ...prev,
    pass,
    qaStatus: pass ? "PASS" : "FAIL_AFTER_RETRIES",
    coverage: verdict.coverage,
    tailQuietPass: probe.tailQuietPass,
    tailMeanDb: probe.tailMeanDb,
    classification: verdict.classification,
    issues: verdict.issues,
    artifacts: verdict.artifacts,
    aliasesApplied: verdict.aliasesApplied,
    canonicalScript: verdict.canonicalScript,
    canonicalTranscript: verdict.canonicalTranscript,
    judgeVersion: JUDGE_VERSION,
    normalizerVersion: NORMALIZER_VERSION,
    probe: {
      ...(prev.probe || {}),
      ...probe
    },
    rejudgedAt: new Date().toISOString()
  };
  fs.writeFileSync(qaPath, JSON.stringify(updated, null, 2));
  return updated;
}

export async function bakeSingleOmniClip({
  outMp4,
  scriptText,
  label = "clip",
  shortClip = false,
  forceRegenerate = false,
  allowQaDegraded = false,
  maxAttempts = MAX_OMNI_ATTEMPTS,
  project = "ramp-portal-dev",
  refs = null,
  token = "",
  expressiveMode = false,
  expressionCue = "",
  firstFramePath = "",
  metaExtra = {}
}) {
  const qaPath = `${outMp4}.qa.json`;
  const activeRefs = refs || (await prepareOmniRefs());
  const hasFirstFrame = Boolean(firstFramePath && fs.existsSync(firstFramePath));
  const firstFrameSha256 = hasFirstFrame ? sha256File(firstFramePath) : "";
  const fullPrompt = buildOmniPrompt(scriptText, {
    shortClip,
    expressiveMode,
    expressionCue,
    hasFirstFrame
  });
  const cacheKey = computeOmniCacheKey({
    engine: OMNI_ENGINE_MODEL,
    fullPrompt,
    trimmedVoiceSha256: activeRefs.trimmedVoiceSha256,
    avatarSha256: activeRefs.avatarSha256,
    firstFrameSha256
  });

  if (!forceRegenerate && fs.existsSync(outMp4) && fs.existsSync(qaPath)) {
    try {
      const prev = JSON.parse(fs.readFileSync(qaPath, "utf8"));
      if (prev.script === scriptText && (!prev.cacheKey || prev.cacheKey === cacheKey)) {
        const rejudged = await rejudgeExistingQaRecord(outMp4, qaPath);
        if (rejudged.pass) {
          return { mp4Path: outMp4, qa: rejudged, cached: true };
        }
      }
    } catch {
      // Fall through to re-bake
    }
  }

  const authToken = token || (await getVertexAccessToken().catch(() => ""));
  const runTag = `${process.pid}_${Math.random().toString(36).slice(2, 7)}`;
  let bestCandidate = null;
  let lastQaRec = null;

  for (let round = 1; round <= maxAttempts; round++) {
    const roundPrompt =
      round === 1
        ? fullPrompt
        : buildOmniPrompt(scriptText, {
            shortClip,
            retryRound: round,
            lastIssues: lastQaRec?.issues || [],
            expressiveMode,
            expressionCue,
            hasFirstFrame
          });
    const tmpReq = `/tmp/omni_req_${runTag}_${label}_r${round}.json`;
    const tmpOut = `/tmp/omni_out_${runTag}_${label}_r${round}.mp4`;
    try {
      fs.rmSync(tmpOut, { force: true });
    } catch {}
    const reqParts = [{ text: roundPrompt }];
    if (hasFirstFrame) {
      const ffMime = /\.png$/i.test(firstFramePath) ? "image/png" : "image/jpeg";
      reqParts.push({
        inline_data: { mime_type: ffMime, data: firstFramePath },
        asset_metadata: { consented: true, label: "first_frame" }
      });
    }
    if (expressiveMode || hasFirstFrame) {
      reqParts.push({
        inline_data: { mime_type: "image/jpeg", data: activeRefs.tmpFace },
        asset_metadata: { consented: true, label: "reference_image", group: "1" }
      });
      reqParts.push({
        inline_data: { mime_type: "audio/wav", data: activeRefs.tmpVoice },
        asset_metadata: { consented: true, label: "reference_audio", group: "1" }
      });
    } else {
      reqParts.push({ inline_data: { mime_type: "image/jpeg", data: activeRefs.tmpFace } });
      reqParts.push({ inline_data: { mime_type: "audio/wav", data: activeRefs.tmpVoice } });
    }
    fs.writeFileSync(
      tmpReq,
      JSON.stringify({
        model: OMNI_ENGINE_MODEL,
        contents: [
          {
            role: "user",
            parts: reqParts
          }
        ],
        generation_config: { response_modalities: ["VIDEO"] }
      })
    );

    const t0 = Date.now();
    try {
      await execFileAsync(
        OMNI_GENERATE_BIN,
        ["-prod", "-timeout=120s", `-output=${tmpOut}`, `-request=${tmpReq}`],
        { encoding: "utf8", timeout: 135000 }
      );
    } catch (rpcErr) {
      console.warn(`  [Omni ${label}] Round ${round}/${maxAttempts} RPC error: ${String(rpcErr.message || rpcErr).slice(0, 140)}`);
      try {
        fs.rmSync(tmpReq, { force: true });
        fs.rmSync(tmpOut, { force: true });
      } catch {}
      continue;
    } finally {
      try {
        fs.rmSync(tmpReq, { force: true });
      } catch {}
    }

    if (!fs.existsSync(tmpOut) || fs.statSync(tmpOut).size < 100000) {
      try {
        fs.rmSync(tmpOut, { force: true });
      } catch {}
      continue;
    }

    fs.mkdirSync(path.dirname(outMp4), { recursive: true });
    fs.copyFileSync(tmpOut, outMp4);
    try {
      fs.rmSync(tmpOut, { force: true });
    } catch {}

    const probe = probeMp4HealthSync(outMp4);
    const transcript = await transcribeMp4WithVertex(outMp4, { project, token: authToken });
    const verdict = judgeShotTranscript(scriptText, transcript, { tailQuietPass: probe.tailQuietPass });
    const pass = Boolean(probe.isNativePureBundle && probe.tailQuietPass && verdict.pass);

    const qaRec = {
      ...metaExtra,
      script: scriptText,
      transcript,
      pass,
      coverage: verdict.coverage,
      classification: verdict.classification,
      issues: verdict.issues,
      artifacts: verdict.artifacts,
      aliasesApplied: verdict.aliasesApplied,
      canonicalScript: verdict.canonicalScript,
      canonicalTranscript: verdict.canonicalTranscript,
      cacheKey,
      judgeVersion: JUDGE_VERSION,
      normalizerVersion: NORMALIZER_VERSION,
      probe,
      round,
      elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(1)),
      checkedAt: new Date().toISOString()
    };
    lastQaRec = qaRec;

    if (pass) {
      fs.writeFileSync(qaPath, JSON.stringify(qaRec, null, 2));
      return { mp4Path: outMp4, qa: qaRec, cached: false };
    }

    if (!bestCandidate || qaRec.coverage > bestCandidate.qaRec.coverage) {
      bestCandidate = { qaRec, buf: fs.readFileSync(outMp4) };
    }
    console.warn(`  [Omni ${label}] Round ${round}/${maxAttempts} QA failed: ${verdict.issues.join(", ")}`);
  }

  if (bestCandidate) {
    fs.writeFileSync(outMp4, bestCandidate.buf);
    const failRec = {
      ...bestCandidate.qaRec,
      pass: false,
      qaDegraded: Boolean(allowQaDegraded)
    };
    fs.writeFileSync(qaPath, JSON.stringify(failRec, null, 2));
    lastQaRec = failRec;
  }

  if (allowQaDegraded && lastQaRec) {
    return { mp4Path: outMp4, qa: lastQaRec, cached: false, qaDegraded: true };
  }

  throw new Error(
    `Omni 1.2 clip "${label}" failed fail-closed QA after ${maxAttempts} attempts: ${JSON.stringify(lastQaRec?.issues || ["generation_failed"])}`
  );
}

export async function bakePureOmniDigitalTwinForDemo({
  slug,
  demoSlug,
  omniDir: explicitOmniDir,
  generatedAssetsDir = GENERATED_ASSETS_DIR,
  archSlides,
  slides = [],
  personaId,
  twinId = DEFAULT_TWIN_ID,
  displayName = DEFAULT_TWIN_DISPLAY_NAME,
  avatarPath = DEFAULT_TWIN_AVATAR,
  voicePath = DEFAULT_TWIN_VOICE,
  project = "ramp-portal-dev",
  forceOverwrite = false,
  forceRegenerate = false,
  allowQaDegraded = false,
  shortClip = false,
  concurrency = 4,
  onlySlides = null,
  log = () => {},
  onProgress = () => {}
}) {
  const activeSlug = slug || demoSlug;
  const activeTwinId = personaId || twinId;
  const activeSlides = archSlides || slides || [];
  const activeForce = Boolean(forceOverwrite || forceRegenerate);

  const readiness = checkPureOmni12Readiness({ avatarPath, voicePath });
  if (!readiness.ok) {
    throw new Error(`Pure Omni 1.2 readiness check failed: ${JSON.stringify(readiness)}`);
  }
  const omniDir = explicitOmniDir || path.join(generatedAssetsDir, activeSlug, "omni-video");
  fs.mkdirSync(omniDir, { recursive: true });

  const refs = await prepareOmniRefs({ twinId: activeTwinId, avatarPath, voicePath });
  const token = await getVertexAccessToken().catch(() => "");
  const totalSlides = activeSlides.length || 24;
  const slideNums = Array.from({ length: totalSlides }, (_, idx) => idx + 1).filter(num =>
    !onlySlides || onlySlides.has(num)
  );

  const results = {};
  const queue = [...slideNums];
  let doneCount = 0;

  const workers = Array.from({ length: Math.min(concurrency, queue.length || 1) }, async () => {
    while (queue.length > 0) {
      const slideNum = queue.shift();
      if (!slideNum) break;
      const pad = String(slideNum).padStart(2, "0");
      const slideObj = activeSlides[slideNum - 1] || {};
      const scriptText =
        (activeSlug === "model-armor-dlp-ai-firewall" && MODEL_ARMOR_24_SCRIPTS[slideNum]) ||
        synthesizeConversationalScript(slideObj, slideNum - 1, activeSlug);
      const outMp4 = path.join(omniDir, `slide_${pad}_${activeTwinId}.mp4`);
      const outMp3 = path.join(omniDir, `slide_${pad}_${activeTwinId}.mp3`);

      const baked = await bakeSingleOmniClip({
        outMp4,
        scriptText,
        label: `slide_${pad}`,
        shortClip,
        forceRegenerate: activeForce,
        allowQaDegraded,
        project,
        refs,
        token,
        metaExtra: { slideNum, personaId: activeTwinId, engine: OMNI_ENGINE_MODEL }
      });
      await execFileAsync(
        "ffmpeg",
        ["-y", "-v", "error", "-i", outMp4, "-vn", "-acodec", "libmp3lame", "-q:a", "2", outMp3],
        { timeout: 15000 }
      ).catch(() => {});

      results[slideNum] = baked.qa;
      doneCount += 1;
      log(
        `  [Slide ${pad}] QA ${baked.qa.pass ? "PASS" : "FAIL"} (coverage=${Math.round((baked.qa.coverage || 0) * 100)}%, tailQuietPass=${baked.qa.probe?.tailQuietPass})`
      );
      onProgress(doneCount, slideNums.length, baked.qa);
    }
  });

  await Promise.all(workers);

  const assetVer = Date.now();
  const isScreenshotsOmniDir = omniDir.includes(`${path.sep}screenshots${path.sep}omni-video${path.sep}`);
  const urlBase = isScreenshotsOmniDir
    ? `/screenshots/omni-video/${activeSlug}`
    : `/generated-assets/${activeSlug}/omni-video`;
  const allSlideItems = [];
  for (let num = 1; num <= totalSlides; num++) {
    const pad = String(num).padStart(2, "0");
    const qaPath = path.join(omniDir, `slide_${pad}_${activeTwinId}.mp4.qa.json`);
    let qaRec = results[num] || null;
    if (!qaRec && fs.existsSync(qaPath)) {
      try {
        qaRec = JSON.parse(fs.readFileSync(qaPath, "utf8"));
      } catch {}
    }
    if (qaRec) {
      allSlideItems.push({
        slideNum: num,
        slideNumber: num,
        personaId: activeTwinId,
        spokenScript: qaRec.script,
        transcript: qaRec.transcript || "",
        qaPass: Boolean(qaRec.pass),
        qaStatus: qaRec.pass ? "PASS" : "FAIL_AFTER_RETRIES",
        coverage: qaRec.coverage,
        tailQuietPass: qaRec.probe?.tailQuietPass,
        durationSec: qaRec.probe?.durationSec || 0,
        bytes: qaRec.probe?.bytes || 0,
        motionDiff: qaRec.probe?.motionDiff || 0,
        isNativePureBundle: Boolean(qaRec.probe?.isNativePureBundle),
        videoUrl: `${urlBase}/slide_${pad}_${activeTwinId}.mp4?v=${assetVer}`,
        mp3Url: `${urlBase}/slide_${pad}_${activeTwinId}.mp3?v=${assetVer}`
      });
    }
  }

  const readyCount = allSlideItems.filter(s => s.isNativePureBundle && s.durationSec > 0).length;
  const nativeBundleCount = allSlideItems.filter(s => s.isNativePureBundle).length;
  const qaPassCount = allSlideItems.filter(s => s.qaPass).length;

  const manifest = {
    demoKey: activeSlug,
    demoSlug: activeSlug,
    personaId: activeTwinId,
    displayName,
    engine: OMNI_ENGINE_MODEL,
    lipSyncMode: "native_omni_1_2_bundle",
    avatarUrl: "/screenshots/avatars/cloud-ai-digital-twin.jpg",
    generatedAt: new Date().toISOString(),
    totalSlides,
    readyCount,
    nativeBundleCount,
    qaPassCount,
    ready: qaPassCount === totalSlides,
    qaPass: qaPassCount === totalSlides,
    slides: allSlideItems
  };

  fs.writeFileSync(path.join(omniDir, "manifest.json"), JSON.stringify(manifest, null, 2));
  return manifest;
}
