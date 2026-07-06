import os
import json
import string

from dotenv import load_dotenv
from groq import Groq

def punc_density_score(text: str) -> float | None:
    '''
    Returns a score between 0 and 1 indicating the density of 
    punctuation in the text.
    '''
    
    words = text.split()

    # None because 0 indicates human written
    if len(words) == 0:
        return None

    punc_set = set(string.punctuation)

    total_punc = [char for char in text if char in punc_set]
    
    return len(total_punc)/len(words)

load_dotenv()

def _get_groq_client():
    """Initialize and return a Groq client using GROQ_API_KEY from .env."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY not set. Add it to a .env file in the project root."
        )
    return Groq(api_key=api_key)

def llm_classifier_score(text: str) -> float:
    '''
    Returns a score between 0 and 1 indicating the LLM's analysis of 
    whether the text is human generated.
    '''
    '''
    1. Prompt
    2. Call model
    3. Validate response
    4. Return
    ''' 

    _SYSTEM_PROMPT = '''You are content moderator analyzing the provided text to understand if it was AI generated or not. 
    Please assess for variances in style, tone, sentence structure, and any other pattern that indicates creativity. 
    Your response should only consist of a single number between 1 and 0, where the closer an answer is to 1, the more likely it is AI generated.'''
    client = _get_groq_client()

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"This is the creative text: {text}"},
        ],
    )

    parsed_response = response.choices[0].message.content

    try:
        score = float(parsed_response)
    except Exception as e:
        print(f"Exception: {e}")
        score = 0.5


    return score

def get_combined_score(text: str) -> dict:
    '''
    Returns the average between the detector scores of AI generated content on 
    the provided text.
    '''

    punc_score = punc_density_score(text)
    llm_score = llm_classifier_score(text)

    punc_weight = 0.2
    llm_weight = 0.8
    

    return {'weighted_score': (punc_score*punc_weight + llm_score*llm_weight), 
            'punc_score': punc_score, 
            'llm_score': llm_score}

if __name__ == "__main__":
    text = '''The relationship between monetary policy and asset price inflation has been 
extensively studied in the literature. Central banks face a fundamental tension 
between their mandate for price stability and the unintended consequences of 
prolonged low interest rates on equity and real estate valuations.'''
    
    #print(punc_density_score(text))
    #print(llm_classifier_score(text))
    print(get_combined_score(text))

