from flask import Flask, request, jsonify

app = Flask(__name__)

from bi_agent import answer_question


from flask import render_template

@app.route("/")
def home():
    return render_template("index.html")



@app.route("/ask", methods=["POST"])
def ask():
    data = request.json
    question = data.get("question")

    answer = answer_question(question)

    return jsonify({"answer": answer})



import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

