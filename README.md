# ai201-project4-provenance-guard

# Project 4 Planning: Provenance Guard

---

## What Provenance Guard Does

Provenance Gauard is a content moderator that checks work submitted by users if it's AI generated in efforts to preserve autheniticity and protect ownership in a forum dedicated to sharing original, creative work.

## Architecture Diagram

```mermaid
flowchart TB
    n6["responder.py<br>Request reaches /submit endpoint"] --> n2["detector.py<br>Punctuation detection"] & n3["detector.py<br>LLM classifier"]
    n3 --> n4["Confidence score"]
    n2 --> n4
    n4 --> n5["responder.py<br>Transparency label"]
    n5 --Log created--> n7["Response returned"]
    n8["Request limit exceeded?"] -- No --> n6
    n8 -- Yes --> n10["Request blocked"]
    n9["User submits creative work"] --> n8
    n12["Request reaches /appeal endpoint"] --> n11["Find og request based on given id"]
    n15["User submits appeal"] --> n12
    n19["User requests log"] --> n20["Entire log sent back"]
    n11 --> n21["Extract reason from query"]
    n21 -- Log updated: status, reasoning --> n22["Return confirmation"]


    n6@{ shape: rect}
    n8@{ shape: diam}
    n9@{ shape: rect}
    n12@{ shape: rect}
    n11@{ shape: rect}
    n15@{ shape: rect}
    n19@{ shape: rect}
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

If LLM response cannot be parsed due to unexpected formatting, then the response should default to a score of 0.5 to mark uncertainty. That way, a user can appeal if need be. We don't want to mistakingly flag work as AI generated so as to not discourage writers, but at the same time, we want to make sure the space is fair towards the writers that put in their own work.

---

## /submit -> app.py

#### Input / Output Contract

**Input:**
| Parameter | Type | Description |
| --------- | ----- | ------------------------ |
| `text` | `str` | The user's creative work |

**Output (in form of json Response object):**

| Parameter     | Type    | Description                                                         |
| ------------- | ------- | ------------------------------------------------------------------- |
| `atrribution` | `str`   | Attribution decision                                                |
| `confidence`  | `float` | Weighted score                                                      |
| `label`       | `str`   | Display corresponding to the label associated with the score        |
| `id`          | `int`   | Unqiue id for their request in case they'd like to submit an appeal |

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

Note: I didn't end up implementing strict guardrails around this, but I'm assuming before you update, you run a lookup to the database to check what attribution decision was received. I handled this by just guiding the user in my label message.

### Input / Output Contract

**Input:**
| Parameter | Type | Description |
| ---------- | ----- | ---------------------------------------------------- |
| `id` | `str` | Original id of the submission|
| `reasoning` | `str` | Reason for appeal|

**Output:**
| Parameter | Type | Description |
| ------------- | ------- | ------------------------------------------------------------ |
| `message` | `str` | Helper message |

---

## Auditor (auditor.py)

<!-- What does a developer reviewing 10,000 logged interactions actually need to see? What would you want if you discovered a cluster of questions where the classifier was consistently wrong? -->

**Log format:**
| Parameter | Type | Description |
| ---------- | ----- | ---------------------------------------------------- |
| `id` | `str` | Unique id given for each submission |
| `text` | `str` | Submitted text |
| `creator_id` | `str` | Unique id given to each user |
| `punc_score` | `int` | Punctuation density score |
| `llm_score` | `int` | Semantics score from LLM |
| `avg_score` | `int` | Confidence score given by avg of detector scores |
| `attribution` | `str` | Attribution decision given |
| `status` | `str` | Status of request |
| `appeal_reason` | `str` \| None | Reasoning behind appeal |

I kept the detectors score separate in case one wanted to know if one of the detectors were consistently not aligned. That way you can isolate whether one of the functions has a bug.

### /log

**Entries:**
{
"entries": [
{
"appeal_reason": "English is not my first language.",
"attribution": "Uncertain",
"confidence": 0.6493023255813954,
"creator_id": "user-2",
"llm_score": 0.8,
"punctuation_score": 0.046511627906976744,
"status": "pending review",
"submission_id": "003e2bfb-0d24-48ac-87d7-e59ad2505334",
"submission_text": "The relationship between monetary policy and asset price inflation has been extensively studied in the literature. Central banks face a fundamental tension between their mandate for price stability and the unintended consequences of prolonged low interest rates on equity and real estate valuations.",
"timestamp": "2026-07-06T05:12:45.329689+00:00"
},
{
"appeal_reason": null,
"attribution": "AI-generated",
"confidence": 0.6744827586206897,
"creator_id": "test-user-1",
"llm_score": 0.8,
"punctuation_score": 0.1724137931034483,
"status": "scored",
"submission_id": "eb7c2672-f32b-4cf7-934a-5e9452c49c2a",
"submission_text": "The sun dipped below the horizon, painting the sky in hues of amber and rose. I sat on the porch, coffee in hand, watching the neighborhood slowly go quiet.",
"timestamp": "2026-07-06T05:08:28.670134+00:00"
},
{
"appeal_reason": null,
"attribution": "AI-generated",
"confidence": 0.6632558139534885,
"creator_id": "test-user-1",
"llm_score": 0.8,
"punctuation_score": 0.11627906976744186,
"status": "scored",
"submission_id": "a6069a19-2e66-4042-95ae-30ffd29f0805",
"submission_text": "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment.",
"timestamp": "2026-07-06T05:04:13.824355+00:00"
},
{
"appeal_reason": null,
"attribution": "Human-written",
"confidence": 0.19333333333333336,
"creator_id": "test-user-1",
"llm_score": 0.2,
"punctuation_score": 0.16666666666666666,
"status": "scored",
"submission_id": "25d6b96a-a146-4e3a-954f-a05d9c0c7f44",
"submission_text": "The sun dipped below the horizon.",
"timestamp": "2026-07-06T05:03:10.831385+00:00"
},
{
"appeal_reason": null,
"attribution": "Human-written",
"confidence": 0.19333333333333336,
"creator_id": "test-user-1",
"llm_score": 0.2,
"punctuation_score": 0.16666666666666666,
"status": "scored",
"submission_id": "8f4d1954-642c-47bd-b709-1107b1e49209",
"submission_text": "The sun dipped below the horizon.",
"timestamp": "2026-07-06T04:42:51.930260+00:00"
}
]
}

---

## Anticipated edge cases

As I mentioned, short poems or people who don't use a lot of variability in their style of writing may not score well on the stylometric heuristic.

## Reflection

My punctuation density heuristic was awful. Itt pretty much had low scores across the board for all the different test cases. That tells me that maybe punctuation isn't as great of an indicator when it comes to detecting AI generated work as it's not as expressively used and variable as I thought.

I ended up weighing the scores differently to give more weight to the llm score. Because I will say, that on text that the llm wasn't necessarily correct on (the very formal human one), it helped balance it out. I'm not sure how mathematically sound that decision was, but I thought that it helped offset the llm, and since I want to decrease false positives anyways, I didn't mind it.

## AI Usage plan

For the design process, I asked AI to help me come up with the most optimal stylometric heuristic given the use case. For the coding process, I used the AI to guide me in the codigng process. It was most helpful with breaking down Flask and SQLite syntax because I wanted to understand how some of the helper code provided work.
