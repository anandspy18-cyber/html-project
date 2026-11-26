# Product Requirements Document: FindIt

**Track:** Campus Life & Student Experience
**Hackathon:** CODE FLUX, Lovely Professional University — Sept 11–13, 2026
**Version:** 1.0 (Hackathon MVP)

---

## 1. Problem Statement

Lovely Professional University houses over 30,000 students across a sprawling, high-density campus. Items are lost and found constantly — ID cards, water bottles, chargers, keys, bags — but there is no efficient way to connect a person who lost something with the person (or security office) who found it.

Existing solutions fail because:
- Physical lost-and-found counters require someone to physically go check, often too late.
- Text-based WhatsApp groups or noticeboards rely on people accurately describing items in words, which is unreliable and unsearchable.
- There is no way to know an item was found unless you happen to see the post.

**Core insight:** Most lost items are visually distinctive. Matching by *what something looks like* is more reliable than matching by *how someone describes it in words*.

---

## 2. Goal

Build a working prototype that lets any student report a lost or found item with a photo, and automatically surfaces likely matches using visual similarity — closing the loop faster than any manual system.

### Success looks like (for the demo)
- A judge can post a "lost" item on stage and see a correct match against a pre-seeded "found" item within seconds.
- The matching feels noticeably smarter than a keyword search would be.

---

## 3. Non-Goals (for the 36-hour MVP)

- No payment, rewards, or monetary incentive system.
- No verification of item ownership (out of scope — flagged as a future consideration).
- No campus-wide security integration (framed as a future partnership, not built now).
- No native mobile app — a responsive web app is sufficient.
- No user accounts beyond a lightweight name/contact field (no full auth system unless time allows).

---

## 4. Target Users

| User | Need |
|---|---|
| Student who lost something | Report it fast, get notified when a likely match appears |
| Student who found something | Report it fast, do the right thing with minimal effort |
| Campus security / lost-and-found desk (future) | Central dashboard of unclaimed items |

---

## 5. Core User Stories

1. **As a student who lost an item**, I want to post a photo and short description so that the system can look for matches automatically.
2. **As a student who found an item**, I want to post it in under 30 seconds so that reporting feels effortless, not like a chore.
3. **As either user**, I want to see a ranked list of likely matches (not just exact keyword hits) so that mismatched descriptions don't cause me to miss my item.
4. **As either user**, I want a way to confirm a match and get in touch (chat or contact reveal) so that we can arrange a handoff.
5. **As a user browsing**, I want to filter by building/location and date so that I can narrow down results manually if auto-matching misses something.

---

## 6. Feature Scope

### MVP (must-build, in priority order)
1. **Report flow** — form to post an item as "Lost" or "Found": photo upload, short text description, location (building/hostel dropdown), timestamp (auto).
2. **Matching engine** — on new post, generate an image embedding (pretrained model, e.g. MobileNet or CLIP) and compute similarity against all opposite-type items. Surface top N matches above a similarity threshold.
3. **Match review UI** — side-by-side view of the reported item and its top matches, with a "This is it" confirm action.
4. **Contact/chat reveal** — once confirmed, both parties can see a way to contact each other (simple in-app message thread or revealed contact info).
5. **Browse/search fallback** — a simple list/grid of all open lost & found posts, filterable by location and date, for manual browsing when auto-match isn't confident.

### Stretch Goals (only if MVP is done with hours to spare)
- **Hotspot heatmap** — visualize which campus locations generate the most lost items (library, mess, gym, hostels).
- **Push/email notification** when a new match appears for an existing post.
- **Admin view** for a "campus security" role to see all unclaimed items in one dashboard.

### Explicitly Out of Scope
- Space-finder and event-discovery features (separate problem statements under the same track — do not dilute focus onto them).

---

## 7. Technical Approach

| Layer | Approach |
|---|---|
| Frontend | React/Next.js (or whatever the team is fastest in) — mobile-responsive |
| Backend | Node/Express or FastAPI — simple REST API |
| Database | Supabase/Firebase (fastest to set up) or Postgres |
| Image matching | Pretrained embedding model (MobileNet or CLIP) — run client-side via TensorFlow.js if possible, to avoid API/internet dependency during the live demo |
| Similarity search | Cosine similarity over stored embeddings — no need for a dedicated vector DB at this scale |
| Hosting | Vercel/Render/local tunnel for demo day |

**Key technical risk:** relying on a hosted API for embeddings if venue Wi-Fi is unreliable. Mitigation: use an in-browser model (TensorFlow.js) that runs fully offline once loaded.

---

## 8. Success Metrics (for the pitch, framed as real-world impact)

- Time-to-match: seconds (auto) vs. days (physical lost-and-found desk).
- Reduction in effort to report: one photo + one line vs. filling a physical form.
- Long-term: potential adoption by LPU's security/student welfare office as the official lost-and-found channel.

---

## 9. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Matching engine gives false positives/negatives on stage | Pre-seed realistic demo data (15–20 items) and test the exact demo flow beforehand |
| No internet/Wi-Fi congestion during demo | Use client-side (offline-capable) embedding model |
| Team runs out of time | MVP is strictly scoped; stretch features are optional and cut first |
| Judges question real-world adoption | Have a one-line answer ready: pilot with the student welfare wing/security desk post-hackathon |

---

## 10. Timeline (36 hours)

| Phase | Hours | Deliverable |
|---|---|---|
| Scope lock | 0–2 | Finalized feature list, wireframes |
| Backend + data model | 2–8 | API + DB schema live |
| Matching engine | 8–16 | Working embedding + similarity search |
| Frontend | 8–20 | Report flow, browse, match review UI |
| Integration | 20–26 | End-to-end flow working |
| Demo data + polish | 26–32 | Seeded data, UI polish, bug fixes |
| Rehearsal | 32–36 | Full demo run-through, backup plan tested |
