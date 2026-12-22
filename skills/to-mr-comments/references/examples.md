# Comment Examples

Four comments that earn their place in a review, plus one anti-example that should be skipped. Notice there are no Jira-style metadata banners or arbitrary word caps — each comment is sized to the complexity of the finding.

---

## 1. Blocking bug / performance — concise with repro

**Anchor:** `src/components/VSlider/VSlider.tsx:118` (range `118-124`, verified at `abc1234`)

```markdown
blocker · bug: `panGesture.onChange` dispatches `scheduleOnRN` on every pan tick, which fires up to ~120 calls/s at 120Hz and stalls the JS bridge during fast drags.

Throttling the JS callback to ~32ms (or keeping intermediate updates on the UI thread until `onEnd`) keeps the thumb at native frame rate while cutting bridge traffic by ~75%.

**Steps to Reproduce**
1. Open a post with a media slider.
2. Drag the thumb quickly from 0 to 100.
3. Watch the thumb lag behind the finger by roughly two frames.

**Expected:** The thumb tracks the finger smoothly.
**Actual:** It stutters at high tick rates.
```

**Why it passes:** Unbounded per-frame bridge cost, concrete measurement, verified diff anchor, and brief repro steps for a user-visible stutter.

---

## 2. Deeper correctness / state-flow — sized to the complexity

**Anchor:** `src/sync/outboxWorker.ts:74` (range `74-96`, verified at `abc1234`)

```markdown
blocker · bug: `flushOutbox()` marks items as `sent` before awaiting `ackBatch()`, so a network timeout or app backgrounding between those two calls silently drops mutations.

Here is the sequence when the connection drops mid-flush:
1. `flushOutbox()` reads `pending` rows at line 74 and flips their local status to `sent` at line 79.
2. `await api.postBatch(items)` throws on timeout at line 84.
3. The `catch` block at line 91 logs the error and returns, leaving those rows in `sent` — so the next `flushOutbox()` cycle skips them permanently.

Moving the `sent` transition inside the post-`ackBatch` transaction (or resetting `sent` back to `pending` on failure) avoids the silent drop. If `postBatch` is not idempotent yet, we will also want a client-generated `idempotencyKey` per item so retries don't duplicate writes.
```

**Why it passes:** A subtle state-transition bug across async boundaries cannot be explained clearly in two sentences. Taking the space to trace the exact failure sequence saves the author a round-trip.

---

## 3. Open question — edge case

**Anchor:** `src/range.ts:10` (verified at `abc1234`)

```markdown
question: Can `max === min` reach this division while the media duration is still loading? If so, `value / (max - min)` evaluates to `NaN` and propagates into the store. What should the percentage be during that loading window?
```

**Why it passes:** Reachable wrong output (`NaN`) with an open product/state question. It asks directly without lecturing.

---

## 4. Mechanical suggestion — native GitLab suggestion block

**Anchor:** `src/query/useJobs.ts:42` (verified at `abc1234`)

````markdown
suggestion: Guard the empty page before mapping so it doesn't produce `[undefined]` and render a blank row:

```suggestion:-0+0
if (!page.items.length) {
  return [];
}
```
````

**Why it passes:** Concrete wrong output and a clean, one-click replacement.

---

## Rejected anti-example

Do not emit comments like this:

```markdown
Consolidate LTR direction enforcement across media player containers

The footer media controls now enforce `direction: 'ltr'` directly in `PostCloudMeetingFooterFinished.tsx` and `AudioItemSliderContainer.tsx`. Let's make sure this pattern is uniformly used instead of legacy `flexDirection` flipping across all player sub-views so media controls stay strictly left-to-right in RTL mode.
```

**Why it is skipped:**
- **Unbounded audit:** "Across all player sub-views" is a repo-wide survey, not a finding the diff can satisfy.
- **No single anchor:** Two files are named without a line number or a specific broken control.
- **No concrete consequence:** It reads like a preference rather than a verified bug.
