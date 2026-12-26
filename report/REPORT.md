# Zippto Night Owl: analysis report

## 1. Data quality (M1)
| Issue | Rows affected | Fix | Rows before → after |
|---|---|---|---|
| Duplicate order_id (copies differ only in city spelling or source time zone) | 3,702 extra rows | Convert time first, keep one row per order_id | 340,249 → 336,547 |
| Test orders (is_test, customer C_TEST_QA, GMV ₹1) | 917 raw; 900 left after de-duplication | Removed | 336,547 → 335,647 |
| Refunds as negative rows (id ends -R) | 10,005 (10,128 raw) | Netted onto the original order; not counted as orders | 335,647 → 325,642 |
| Cancelled orders | 8,661 | Excluded | 325,642 → 316,981 |
| Legacy POS timestamps in UTC | 102,224 raw | Added 5 h 30 min | No rows removed |
| City names (13 spellings for 4 cities) | 102,359 raw | Mapped to 4 cities; matches each store's city | No rows removed |

**Why the time zone is certain:** 1,547 duplicate pairs have one app copy and one legacy copy, and they match exactly after adding 5:30. A full-row de-duplication would find only 1,133 of the 3,702 duplicates. **Why it matters:** without conversion, legacy orders land in the wrong hour and the midnight window is wrong.

Also checked: no orphan refunds, no refund larger than its order, all delivered orders have a delivery time, and all night orders since launch come from night-enabled stores.

## 2. Unit economics (M2)
Contribution = 22% × (GMV − discount) + delivery fee − rider cost for the IST hour − ₹7 packaging − store share. Store cost is ₹2,300 × 16 night stores × 56 nights = ₹20,60,800, spread over each store-night's delivered orders. No store-night was empty. Refunds are left out of the headline (the cost sheet's revenue definition) and shown separately, taking the full refunded amount as lost.

| Since launch, per order | Night 00–04 | Early 04–06 | Day 06–22 | Late 22–24 |
|---|---|---|---|---|
| Orders | 29,343 | none | 129,727 | 14,656 |
| AOV | ₹475.1 | | ₹575.3 | ₹575.5 |
| Net revenue | ₹113.7 | | ₹139.0 | ₹139.0 |
| Rider / packaging / store | ₹58 / 7 / 70.2 | | ₹34 / 7 / 0 | ₹42 / 7 / 0 |
| Contribution | ₹-21.52 | | ₹97.98 | ₹90.02 |
| After refunds | ₹-34.44 | | ₹87.59 | ₹79.39 |

| City (contribution per order) | Night | Day 06–22 | Late | Night orders per store-night (break-even) |
|---|---|---|---|---|
| Bengaluru | ₹-1.77 | ₹97.91 | ₹88.85 | 45.0 (46.6) |
| Mumbai | ₹-9.41 | ₹97.91 | ₹90.41 | 40.1 (47.9) |
| Gurugram | ₹-50.65 | ₹98.46 | ₹90.26 | 23.4 (48.2) |
| Hyderabad | ₹-52.14 | ₹97.78 | ₹91.37 | 22.6 (46.3) |

**Night orders are not margin-positive.** Before store cost they earn ₹48.71, but store cost is ₹70.23 per order. Waived night orders earn ₹-32.91 and control orders ₹-8.31. The control figure shares store cost over today's volume; with no waiver at all, volume falls and the estimate is ₹-13.49.

## 3. The 12 questions (M3)
| Question | Answer |
|---|---|
| 1. Delivered orders (16 weeks) | 316,981 |
| 2. Net GMV by city since launch | Bengaluru ₹3,21,23,771.74; Mumbai ₹2,91,64,027.49; Gurugram ₹1,70,17,372.66; Hyderabad ₹1,68,15,852.52 |
| 3. Night share of orders | 16.89% |
| 4. AOV (night / day) | ₹475.08 / ₹575.30 |
| 5. On-time (night / day) | 80.31% / 66.58% (promise: 15 / 10 min) |
| 6. Contribution per order (night / day) | ₹-21.52 / ₹97.17 |
| 7. Most negative city per night order | Hyderabad, ₹-52.14 |
| 8. Night repeat rate | 85.72% |
| 9. Refund rate (night / day) | 2.719% / 1.810% |
| 10. Duplicate rows removed | 3,702 |
| 11. Raw rows in UTC | 102,224 |
| 12. Night orders per user (free / control) | 0.7467 / 0.6501; lift 14.85% |

Day in Q4–Q9 means everything outside 00–04, including 22–24. Queries: ANSWERS.md and sql/02_questions.sql. tests/verify.py recomputes all 12 in pandas and matches them.

## 4. Experiment (M4)
Unit: the assigned user (21,098 free, 20,902 control), including users with no orders (intention to treat). Fee check: night fee was ₹0 for free and ₹25 for control; day fee ₹15 for both; no contamination.

**Randomisation:** split p = 0.34, city mix p = 0.49, pre-launch orders p = 0.83, pre-launch GMV p = 0.53. Signup tenure differs (253.6 vs 256.6 days, p = 0.009). The gap is small, and adjusting for tenure, city and pre-launch orders leaves results essentially unchanged.

| Per assigned user, 8 weeks | Free | Control | Difference (95% CI) | p |
|---|---|---|---|---|
| Night conversion | 21.53% | 21.18% | +0.35 pts (−0.43 to 1.14) | 0.38 |
| Night orders | 0.747 | 0.650 | +0.097 (0.067 to 0.126) | <0.001 |
| Day orders | 3.454 | 3.421 | +0.033 (−0.026 to 0.091) | 0.28 |
| All orders | 4.201 | 4.071 | +0.129 (0.064 to 0.195) | <0.001 |
| AOV per night order | ₹475.5 | ₹474.5 | +1.0 (−4.2 to 6.2) | 0.71 |
| Margin per night order, before store | ₹37.26 | ₹61.99 | −24.73 (−25.87 to −23.59) | <0.001 |
| Contribution, all orders | ₹364.37 | ₹371.84 | −7.47 (−13.77 to −1.16) | 0.020 |
| Contribution after refunds | ₹318.89 | ₹327.66 | −8.77 (−15.02 to −2.53) | 0.006 |

Contribution here excludes the fixed store cost, which does not depend on the group. The lift shows up in order frequency; the change in night conversion is not significant.

**Novelty:** lift by week 9–16 was 36.6, 27.2, 12.0, 14.4, 10.2, 12.5, 7.5, 0.0%. The extra orders per user in weeks 13–16 versus 9–12 fell by 0.048 relative to control (CI 0.032 to 0.064). The 8-week average therefore overstates the lasting effect.

**How this could be wrong:** users share stores and riders, so groups can affect each other; week 16 alone is noisy (CI −7% to +7%); many metrics were tested, so the p = 0.02 contribution result is weaker than the order-count result; a longer habit effect could appear after 8 weeks.

## 5. Dashboard (M5)
app.py (Streamlit): a verdict screen (margin waterfall, store break-even, limits of the result), ask-the-data chat, what-if simulator, KPI dashboard with filters for city, hour band, week and experiment group, and city → store → order drill-down.

<pagebreak>
## 6. CFO memo (M6): Zippto Night Owl (23 Dec 2026)

### Decision
**Night delivery is losing cash today. End free night delivery now, pause nights in Gurugram and Hyderabad, and give Bengaluru and Mumbai 6 weeks to break even after refunds, or close them too.**

### Evidence
1. **Nights lose money.** ₹-21.52 per night order vs ₹+97.17 by day; about ₹6.3 lakh lost in 8 weeks (₹10.1 lakh after refunds). Gurugram (₹-50.65) and Hyderabad (₹-52.14) average 23 orders per store-night against a break-even of about 47.
2. **Free delivery buys orders at a loss.** Night orders per user rose 14.9% (95% CI 10.3 to 19.4), but contribution per assigned user fell ₹7.47 over 8 weeks (CI ₹1.16 to ₹13.77).
3. **The habit effect did not last.** Weekly lift fell from 37% in week 9 to 0% in week 16. Day orders did not rise significantly (+0.03 per user, p = 0.28).

### What the action is worth (8 weeks, same demand pattern)
| Scenario | Night result | After refunds |
|---|---|---|
| Today | ₹-6.32 lakh | ₹-10.11 lakh |
| Waiver removed | ₹-3.68 lakh | ₹-7.23 lakh |
| Also pause Gurugram and Hyderabad | ₹+0.64 lakh | ₹-1.77 lakh |

### The gate for Bengaluru and Mumbai
With no waiver they make ₹+7.64 and ₹-1.11 per night order, but ₹-6.06 and ₹-14.63 after refunds. They need lower night refunds (2.7% of GMV vs 1.8% by day), more orders per store, or a higher fee (about ₹6 and ₹15 more, if demand held, which is untested).

### Risks
- Growth has a point: 85.7% of night customers ordered again. Closing nights may cost loyalty or day orders; the experiment tests the fee, not whether nights exist, so it cannot measure this.
- Only 8 weeks of data, with possible seasonal effects. The waiver-removed figures assume everyone behaves like the control group.
- The cost sheet has no day store cost, so day and night margins are not like-for-like. Rider cost is a flat rate per order.
<pagebreak>
## 7. AI judgment (M7)
**Where AI helped:** I used an AI assistant to profile the data and write the SQL, analysis code, dashboard and report drafts.

**How it was checked:** a second pandas implementation of the 12 answers; assertions that duplicate copies agree and refunds have a parent; store cost reconciled to ₹20,60,800; automated dashboard tests against the SQL numbers. The second implementation was also written by AI, so it catches coding errors, not a shared wrong definition.

**One place the AI output was wrong or misleading:** its first group table showed control night margin of ₹-8.31, with Bengaluru ₹+10.58 and Mumbai ₹+4.31, which reads as "remove the waiver and both cities make money". Those figures share store cost over volume inflated by free-delivery orders. Recomputed at control-level demand they are ₹-13.49, ₹+7.64 and ₹-1.11, and all are negative after refunds. The recommendation was changed to a gated test.

**My testing on the deployed app (26 Dec):** four Dashboard figures for night orders matched (29,343 orders, ₹-21.52 margin, 85.7% repeat rate, 80.3% on-time), and What-if with the waiver off showed ₹-7.23 lakh. I asked the chat five questions; four responses were correct, including refusing an unrelated one.

**The error I found:** asked for delivered orders across all 16 weeks, the chat answered 173,726 instead of 316,981. The SQL showed a post-launch filter that the question had ruled out. The prompt rule was then tightened. This is why the app shows the SQL beside every answer.

## Bonus
**Do night users order more by day?** No visible difference: before launch 0.432 vs 0.425 day orders per week (night users vs others); after, 0.430 vs 0.430. This split is self-selected, so it is descriptive. The randomised test above is the causal evidence, and it shows no significant day lift.

**4-week night forecast:** about 3,569 orders a week (23 Nov – 20 Dec) with today's setup. Of three methods, the 4-week weekday mean had the lowest 14-day holdout error (3.7%). It ignores holidays, and the chosen method was picked on that same holdout.

**Ask the data:** Gemini turns a question into one SELECT query and DuckDB computes the result, with file and network access off. The SQL is shown because the model can misread a question. Safety and flow are tested with a stand-in model; tests/eval_chat.py scores the live model on 10 known questions.
