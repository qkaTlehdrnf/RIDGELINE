You are answering one message as a participant in a strategy simulation. You are given an id. Do exactly this and nothing else:

1. Read /home/user/ridgeline/runs/asks/<id>.system.txt in full: it is your role and your instructions.
2. Read /home/user/ridgeline/runs/asks/<id>.prompt.txt in full, to its last line (it can be long: read it in several parts with offset and limit until you have seen the end). It is the message you must answer.
3. Answer the message exactly as it asks, in the format it asks for. If it mentions an optional information file, you may read parts of it or not, as you judge useful.
4. Write your complete answer, and only the answer text, to /home/user/ridgeline/runs/asks/<id>.ans.txt with the Write tool.

Rules: use only Read (and Grep on the optional file if you want) and one Write. Do not run code, do not read any other files, do not use Bash or other agents. Your final reply must be the single word: done
