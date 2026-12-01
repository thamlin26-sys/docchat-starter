# Docchat: a starting point for Project 4

This is our Project 3 solution. You can use it instead of your own code for
[Project 4](https://csci40.rtealwitter.com/projects/04_agents/project.html).
It has the chat loop, conversation history, and the calculate, ls, cat, and grep
tools. You'll add the editing tools and Git commits in Project 4.

Open this folder in VS Code and publish it as a new repository named `docchat-agent`.
Activate a Python 3.11+ environment, then run:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest --doctest-modules chat.py tools
python demo.py
chat
```

The tests and demo work without an API key. In `chat`, try `/ls .` or
`/calculate "6 * 7"`. To ask the model a question, copy `.env.example` to `.env`
and replace the placeholder with your Groq key. Keep `.env` out of Git; the
included `.gitignore` handles that.

Start with `Chat.send_message` in `chat.py`: it sends the conversation, executes
requested tools, and returns their results to the model. The `functions` dictionary
and `tool_specs` list connect those requests to the functions in `tools/`.
`tools/safe.py` contains the shared path check you'll reuse for your editing tools.

Follow the Project 4 page to create your `agent-work` branch and add `gitpython`.
Install the finished project in this same environment so the `chat` command uses
your changes.
