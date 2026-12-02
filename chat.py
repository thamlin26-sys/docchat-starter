"""A terminal assistant that can read/edit files, run doctests, and commit to Git."""
import argparse
import json
import os
from pathlib import Path
import shlex

from dotenv import load_dotenv
from groq import Groq
from tools._git_utils import get_repo_root
from tools.calculate import calculate
from tools.ls import ls
from tools.cat import cat
from tools.grep import grep
from tools.doctests import doctests
from tools.write_file import write_file
from tools.write_files import write_files
from tools.rm import rm

functions = {
    'calculate': calculate,
    'ls': ls,
    'cat': cat,
    'grep': grep,
    'doctests': doctests,
    'write_file': write_file,
    'write_files': write_files,
    'rm': rm,
}

tool_specs = [
    {'type': 'function', 'function': {
        'name': 'calculate', 'description': 'Evaluate an arithmetic expression.',
        'parameters': {'type': 'object', 'properties': {
            'expression': {'type': 'string'}}, 'required': ['expression']}}},
    {'type': 'function', 'function': {
        'name': 'ls', 'description': 'List a folder inside the working directory.',
        'parameters': {'type': 'object', 'properties': {'path': {'type': 'string'}}}}},
    {'type': 'function', 'function': {
        'name': 'cat', 'description': 'Read a UTF-8 text file.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'grep', 'description': 'Find matching lines in files selected by a glob.',
        'parameters': {'type': 'object', 'properties': {
            'regex': {'type': 'string'}, 'path': {'type': 'string'}},
            'required': ['regex', 'path']}}},
    {'type': 'function', 'function': {
        'name': 'doctests', 'description': 'Run verbose doctests on a Python file.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'write_file',
        'description': 'Write or patch a UTF-8 file, commit with [docchat], and run doctests if Python.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'},
            'contents': {'type': 'string'},
            'commit_message': {'type': 'string'},
            'diff': {'type': 'string'}},
            'required': ['path', 'commit_message']}}},
    {'type': 'function', 'function': {
        'name': 'write_files',
        'description': 'Write or patch multiple UTF-8 files in one commit and return Python doctest reports.',
        'parameters': {'type': 'object', 'properties': {
            'files': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'path': {'type': 'string'},
                        'contents': {'type': 'string'},
                        'diff': {'type': 'string'},
                    },
                    'required': ['path'],
                },
            },
            'commit_message': {'type': 'string'}},
            'required': ['files', 'commit_message']}}},
    {'type': 'function', 'function': {
        'name': 'rm',
        'description': 'Delete files matching a path or glob and commit with [docchat] rm <path>.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
]


def load_agents_instructions(chat, cwd=None):
    """Load AGENTS.md via cat if present in the working tree root."""
    root = Path(cwd or Path.cwd())
    if (root / 'AGENTS.md').is_file():
        instructions = cat('AGENTS.md')
        chat.messages.append({
            'role': 'user',
            'content': f'AGENTS.md:\n{instructions}',
        })


class Chat:
    """Keep the history, including tool requests and results.

    >>> Chat().messages
    []
    >>> from unittest.mock import MagicMock, patch
    >>> reply = MagicMock(content='Ready', tool_calls=None)
    >>> reply.model_dump.return_value = {'role': 'assistant', 'content': 'Ready'}
    >>> client = MagicMock()
    >>> client.chat.completions.create.return_value.choices = [MagicMock(message=reply)]
    >>> conversation = Chat()
    >>> with patch(__name__ + '.Groq', return_value=client):
    ...     conversation.send_message('Hello')
    'Ready'
    >>> conversation.messages
    [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'Ready'}]
    """

    def __init__(self):
        """Start an empty conversation; see the class example."""
        self.messages = []

    def send_message(self, text):
        """Run tool requests until the model answers; see the class example."""
        load_dotenv()
        client = Groq()
        self.messages.append({'role': 'user', 'content': text})
        while True:
            completion = client.chat.completions.create(
                model=os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b'),
                messages=self.messages, tools=tool_specs,
            )
            message = completion.choices[0].message
            self.messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message.content
            for call in message.tool_calls:
                try:
                    arguments = json.loads(call.function.arguments)
                    result = functions[call.function.name](**arguments)
                except (KeyError, ValueError, TypeError, OSError) as error:
                    result = f'Tool error: {error}'
                self.messages.append({
                    'role': 'tool', 'tool_call_id': call.id, 'content': str(result),
                })


def repl(chat=None):
    """Run manual commands without an API key, or send questions to the model.

    >>> from unittest.mock import patch
    >>> with patch('builtins.input', side_effect=['/calculate "6 * 7"', EOFError]):
    ...     repl()
    42
    >>> with patch('builtins.input', side_effect=KeyboardInterrupt):
    ...     repl()
    """
    if chat is None:
        chat = Chat()
    try:
        while True:
            text = input('chat> ')
            if text.startswith('/'):
                name, *arguments = shlex.split(text[1:])
                try:
                    result = functions[name](*arguments)
                except (KeyError, ValueError, TypeError, OSError) as error:
                    result = f'Tool error: {error}'
                print(result)
                chat.messages.append({'role': 'user', 'content': text})
                chat.messages.append({'role': 'assistant', 'content': str(result)})
            else:
                print(chat.send_message(text))
    except (EOFError, KeyboardInterrupt):
        return


def main():
    """Verify Git repo root, optionally load AGENTS.md, and run CLI or REPL.

    >>> import sys, tempfile
    >>> from unittest.mock import patch
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     with patch.object(sys, 'argv', ['chat']):
    ...         main()
    ...     os.chdir(previous)
    Not a Git working tree...
    """
    try:
        get_repo_root(Path.cwd())
    except RuntimeError as error:
        print(f'Error: {error}')
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('message', nargs='?')
    args = parser.parse_args()

    chat = Chat()
    load_agents_instructions(chat, Path.cwd())

    if args.message:
        print(chat.send_message(args.message))
    else:
        repl(chat)


if __name__ == '__main__':
    main()