"""Run the real chat and calculator with two scripted API responses.

Run python demo.py. No API key or network connection is used.
"""
from copy import deepcopy
from unittest.mock import MagicMock, patch
from groq.types.chat import ChatCompletionMessage
from chat import Chat

request = ChatCompletionMessage(
    role='assistant', content=None,
    tool_calls=[{'id': 'demo-1', 'type': 'function', 'function': {
        'name': 'calculate', 'arguments': '{"expression": "6 * 7"}'}}],
)
answer = ChatCompletionMessage(role='assistant', content='The answer is 42.')
client = MagicMock()
client.chat.completions.create.side_effect = [
    MagicMock(choices=[MagicMock(message=request)]),
    MagicMock(choices=[MagicMock(message=answer)]),
]
conversation = Chat()
with patch('chat.Groq', return_value=client):
    print(conversation.send_message('What is six times seven?'))
assert conversation.messages[1]['tool_calls'][0]['id'] == 'demo-1'
assert conversation.messages[2] == {'role': 'tool', 'tool_call_id': 'demo-1', 'content': '42'}
assert conversation.messages[3]['content'] == 'The answer is 42.'
print('History:')
for message in deepcopy(conversation.messages):
    print(message)
