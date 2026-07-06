# Project 4 Planning: Provenance Guard

---

## What Provenance Guard Does

Provenance Gauard is a content moderator that checks work submitted by users if it's AI generated in efforts to preserve autheniticity and protect ownership in a forum dedicated to sharing original, creative work.

## Architecture Diagram

```mermaid
flowchart TB
    n1["Log created for query"] --> n2["detector.py<br>Punctuation detection"] & n3["detector.py<br>LLM classifier"]
    n3 -- Log updated --> n4["Confidence score"]
    n2 -- Log updated --> n4
    n4 -- Log updated --> n5["responder.py<br>Transparency label"]
    n6["responder.py<br>Request reaches /submit endpoint"] --> n1
    n5 --> n7["Response returned"]
    n8["Request limit succeeded?"] -- No --> n6
    n8 -- Yes --> n10["Request blocked"]
    n9["User submits creative work"] --> n8
    n12["Request reaches /appeal endpoint"] --> n11["Find og request based on given id"]
    n13["Rate limiter detects sus behavior"] -- No --> n12
    n13 -- Yes --> n14["Request blocked"]
    n15["User submits appeal"] --> n13
    n19["User requests log"] --> n17["Rate limiter detects sus behavior"]
    n17 --> n20["Entire log sent back"]
    n11 --> n21["Extract reason from query"]
    n21 -- Log updated: status, extracted info --> n22["Return confirmation"]

    n1@{ shape: rect}
    n6@{ shape: rect}
    n8@{ shape: diam}
    n9@{ shape: rect}
    n12@{ shape: rect}
    n11@{ shape: rect}
    n13@{ shape: diam}
    n14@{ shape: rect}
    n15@{ shape: rect}
    n19@{ shape: rect}
    n17@{ shape: diam}
```

## Detection signals (detector.py)

### Punctuation density

This property analyzes the use of punctuation in writing by looking at frequency of punctuation usage. I chose punctuation density because I thought it would best work on both long form and short term content. In the creative space, certain writing form like poems have constraints that may skew the score. For example, when looking at sentence variability, haikus will be scored the same regardless. For TTR, this same scoring issue could happen because the smaller word count makes it easier to obtain a higher score with only a small set of unique words in that case.

**Blind spots:**
Just like for the other two cases (more TTR), I’m sure punctuation density can also score better for smaller length work, but I’m banking on people using punctuation more expressively than words in the creative space. That being said, it’s a huge assumption especially coming from someone that rarely even experiments with punctuation. Another blind spot is that some writers intentionally may write with lower punctuation density, so there could be some accidents there, but I think that the other two (maybe not TTR as much) would have a similar limitation.

#### Input / Output Contract

**Input:**
| Parameter | Type | Description |
| --------- | ----- | ------------------------ |
| `text` | `str` | The user's creative work |

**Output:**

| Parameter | Type  | Description                                                          |
| --------- | ----- | -------------------------------------------------------------------- |
| `score`   | `int` | Score between 1 and 0, indicating if work was human generated or not |

---

### Classifier

In writing, especially creative writing, there’s a lot of style wrapped in intent, tone, or even placement of the words that can’t be measured with a formula. Since an LLM has been trained on human writing, it can better holistically detect the patterns of the text to understand the more implicit elements of creativity.

**Blind spots:**
An LLM is not deterministic, so you're not guaranteed to get the same answer, and you can also get a confidently incorrect answer. You also can’t really trace the rationale behind the confidence score as much. I guess you could generate an output, but that could also be confidently incorrect and baseless.

#### Input / Output Contract

**Input:**
| Parameter | Type | Description |
| --------- | ----- | ------------------------ |
| `text` | `str` | The user's creative work |

**Output:**

| Parameter | Type  | Description                                                          |
| --------- | ----- | -------------------------------------------------------------------- |
| `score`   | `int` | Score between 1 and 0, indicating if work was human generated or not |

#### Uncertainty representation

<!-- What does a confidence score of 0.6 mean to your system? How will you map raw signal outputs to a calibrated score? What threshold separates "likely AI" from "uncertain" from "likely human"? -->

**Attribution Decision**

| Decision               | Definition                                    |
| ---------------------- | --------------------------------------------- |
| `Likely AI-generated`  | Confidence score of > .65                     |
| `Likely Human-written` | Confidence core of < .45                      |
| `Uncertain`            | Confidence core of x, where .45 >= x >= .65\* |

\*Since we want to protect against false positives, we are giving more leeway on the AI generated side to be treated as uncertain, so that writers can be submit for an appeal.

I will be taking the raw outputs from the detectors and combining them into a new weighted average. The average will be compared against the thresholds above.

---

#### Prompt structure

System:
You are content moderator analyzing the provided text to understand if it was AI generated or not. Please assess for variances in style, tone, sentence structure, and any other pattern that indicates creativity.
Your response should only consist of a single number between 1 and 0, where the closer an answer is to 1, the more likely it is AI generated.

User prompt:
Please analyze this creative text: {text}

#### Fallback behavior

If LLM response cannot be parsed due to unexpected formatting, then the response should default to uncertain. That way, a user can appeal if need be. We don't want to mistakingly flag work as AI generated so as to not discourage writers, but at the same time, we want to make sure the space is fair towards the writers that put in their own work.

---

## Responder (responder.py)

#### Input / Output Contract

**Input:**
| Parameter | Type | Description |
| --------- | ----- | ------------------------ |
| `text` | `str` | The user's creative work |

**Output:**

| Parameter      | Type  | Description                                                         |
| -------------- | ----- | ------------------------------------------------------------------- |
| `display_text` | `str` | Text corresponding to the label associated with the score           |
| `id`           | `int` | Unqiue id for their request in case they'd like to submit an appeal |

### Transparency label design

| Label                  | Dispalyed text                                                                                                                                  |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `Likely AI-generated`  | This submission was flagged as AI-generated, but you can appeal with additional context and we will undergo another review.                     |
| `Likely Human-written` | Your submission has been determined to be human-written. Thank you for submission.                                                              |
| `Uncertain`            | We are unable to determine this submission was AI generated. Please submit an appeal with additional context, so we can undergo further review. |

### Fallback for unknown tier

If the function receives a decision result that is not one of the labels, then it should default to uncertain. For the same reasons as [here](#fallback-behavior)

---

## Appeals (appeal.py)

Only 'Uncertain' and 'Likely Ai-generated' work will be eligible for appeals. When the appeal is recieved, the log with the provided id is first located. Then, the status for that entry is updated to "under_review" and the provided reasoning is saved to the reasoning field.

A human reviewer, would see that a request has entered the queue because the queue holds any request with the status "under_review". The request points to all the information in the log including the original text and the reasoning for the appeal.

### Input / Output Contract

**Input:**
| Parameter | Type | Description |
| ---------- | ----- | ---------------------------------------------------- |
| `id` | `str` | Original id of the submission|
| `reasoning` | `str` | Reason for appeal|

**Output:** `None`

---

## Auditor (auditor.py)

<!-- What does a developer reviewing 10,000 logged interactions actually need to see? What would you want if you discovered a cluster of questions where the classifier was consistently wrong? -->

**Log format:**
| Parameter | Type | Description |
| ---------- | ----- | ---------------------------------------------------- |
| `id` | `str` | Unique id given for each submission |
| `text` | `str` | Submitted text |
| `punc_score` | `int` | Punctuation density score |
| `llm_score` | `int` | Semantics score from LLM |
| `avg_score` | `int` | Average score of detectors |
| `label` | `str` | Transparency label given |
| `status` | `str` | Status of request |
| `appeal_reason` | `str` \| None | Reasoning behind appeal |

I kept the detectors score separate in case one wanted to know if one of the detectors were consistently not aligned. That way you can isolate whether one of the functions has a bug.

### Input / Output Contract

**Input:** `None`

**Output:**
| Parameter | Type | Description |
| ---------- | ----- | ---------------------------------------------------- |
| `log` | `list` | List of all the logs for each request |

---

## Anticipated edge cases

As I mentioned, short poems or people who don't use a lot of variability in their style of writing may not score well on the stylometric heuristic.

## AI Usage plan

M3 (submission endpoint + first signal): Which spec sections you'll provide to the AI tool (hint: your detection signals section + the diagram), what you'll ask it to generate (Flask app skeleton + the first signal function), and how you'll verify the output (test with a few inputs directly before wiring into the endpoint).
M4 (second signal + confidence scoring): Which spec sections you'll provide (detection signals + uncertainty representation + diagram), what you'll ask for (second signal function + scoring logic), and what you'll check (do scores vary meaningfully between clearly AI and clearly human text?).
M5 (production layer): Which spec sections you'll provide (label variants + appeals workflow + diagram), what you'll ask for (label generation logic + the /appeal endpoint), and how you'll verify (test all three label variants are reachable and that an appeal updates status correctly).
