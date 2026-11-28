# 8. Lessons and next steps

## Lessons
1. **Most of the work is a rule.** The gate keeps all 59 picks while cutting 3,935 rulings to 220. Inside it, the area alone (UV 61% vs. IV 11%) is the strongest single signal.
2. **Under F2, the arithmetic beats the wording.** A group is worth flagging when its pick rate is above about 15%, so every UV ruling belongs on the list. LLM yes/no decisions can only help on IV.
3. **Zero-shot relevance prompts trade recall for precision.** They don't separate picks. Five prompt versions confirmed it, so stop rewording.
4. **Similarity to past picks isn't relevance.** Suva collects *new* points. Being close to an earlier pick mixes "same topic, new point" (picked) with "same topic, repeat" (skipped). It held at every level: whole text, passages, cards, bge-m3 and Inkling. Use matching as evidence for the judge, not as a score.
5. **Describe how the court reasoned, not what it was about.** *Refines/interprets a rule* and *full legal review* are the first features that separate UV picks, in both directions. Topic features mined from a few examples don't carry over.
6. **Grounding the LLM in Suva's own picks and summaries works better than asking in the abstract.** The judge's *new aspect* is picked about twice as often as *applied*, and it produces the explanation a lawyer needs.
7. **The limit is labels.** With 59 picks (16 IV) in two quarters:
   - no learned list beats the rule in both directions
   - the rule's own IV part flips between quarters
   - single cross-validation cut-offs swing from 0.19 to 0.99
   - check every result in both directions, and report ranges, not single numbers

## Next steps (ranked)

| priority | step | why | effort |
|---|---|---|---|
| High | More labelled quarters (earlier xlsx lists, or more summaries) | Every method is data-limited, IV most of all | depends on Suva |
| High | Verify `court_action` on about 20 rulings against the text | Most of the signal rests on that field | S |
| Medium | Card v2 with more reasoning fields (first ruling on the question, distinguishes a named leading case, departs from cantonal practice) | Reasoning-type knowledge is what carries over | M |
| Medium | Judge v2: loosen *applied*, use 3 references, add an IV-specific "does it carry over to UV?" | The judge is too strict (about 85% *applied*) | M |
| Medium | Shareable page / UI with the ranked 98 and their reasons | The explanation is the deliverable for lawyers | M |
| Low | Inkling middle-layer embeddings for the passage matching | Language-neutral, which may give better evidence pairs | M |
| Low | More operator mining, but on reasoning fields only | Topic-based mining failed | M |

## System improvements noticed along the way
- **The prompt push script overwrites "latest" for every prompt set it knows.** With two sessions working on prompts, push only the set being changed (the pack does this).
- **Pin seeds and sort rows before any CV-based choice.** File order changed the Q2 list from 59 to 63 rulings before the pack switched to a median over 20 CVs.
- **Keep embedding caches (`*.npy`, `*.npz`) out of git.** They're large and can be rebuilt.
