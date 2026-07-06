from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import uuid

from detector import get_combined_score
from auditor import create_log_entry, update_log_entry, read_log


app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)

@app.route("/")
def home():
    return "Provenance Guard is running."

#read the body
# do something
# return json response

@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
def submit():

    AI_GENERATED = 'AI-generated'
    HUMAN_WRITTEN = 'Human-written'
    UNCERTAIN = 'Uncertain'

    ATTRIBUTION_LABELS = {
        AI_GENERATED: '''This submission was flagged as AI-generated, but you can appeal with additional context and we will undergo 
        another review.''' , 
        HUMAN_WRITTEN: '''Your submission has been determined to be human-written. Thank you for submission.''',
        UNCERTAIN: '''We are unable to determine this submission was AI generated. Please submit an appeal with additional context, so we can undergo further review.'''
    }


    '''
    1. Log created
        - time?
        - submission id
        - creator id
        - punc score
        - llm score
        - combined score
        - attribution
        - status
        - appeal reason

    2. Get weighted score
    3. Update log with all scores
    4. Apply transparency label
    5. Send a response

    '''
    data = request.get_json()
    text = data.get("text")

    if not text:
        return jsonify("Please resubmit as we did not receive your text.")
    

    score_details = get_combined_score(text)
    if not score_details:
        confidence_score = 0.5
    else:
     confidence_score = score_details['weighted_score']
    
    if (confidence_score > 0.65):
        attribution = AI_GENERATED
    elif (confidence_score >= 0.45):
        attribution = UNCERTAIN
    else:
        attribution = HUMAN_WRITTEN
    
    label = ATTRIBUTION_LABELS[attribution]


    # create log
    creator_id = data.get("creator_id")
    submission_id = str(uuid.uuid4())
    create_log_entry(submission_id, text, creator_id, score_details, attribution)
    

    return jsonify({
        "content_id": submission_id,
        "attribution": attribution,
        "confidence": confidence_score,
        "label": label,
    })

@app.route("/appeal", methods=["POST"])
def appeal():
    data = request.get_json()
    submission_id = data.get("submission_id")
    reasoning = data.get("creator_reasoning")

    update_log_entry(submission_id, reasoning)
    
    return jsonify({
        "message": "Your appeal was received and is under review.",
    })


@app.route('/log', methods=['GET'])
def get_log():
    return jsonify({"entries": read_log()})



if __name__ == "__main__":
    app.run(port=5001, debug=True)

