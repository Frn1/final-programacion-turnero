import atexit
import os
import subprocess

from server import create_app

if __name__ == "__main__":
    app = create_app(serve_frontend=False)

    # Set up local svelte server if running in debug mode
    # and ensure it only gets set up on the first load, not on any reloads.
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        print(
            "--- App running in debug mode from local machine, opening svelte dev server..."
        )
        svelte_server = subprocess.Popen(
            ["npm", "run", "dev"],
            cwd="frontend",
            stdout=subprocess.PIPE,
            text=True,
        )
        atexit.register(svelte_server.terminate)
        LOCAL_STR = "Local:"
        line: str = ""
        while svelte_server.stdout and LOCAL_STR not in (
            line := svelte_server.stdout.readline()
        ):
            print(line, end="")
        host = line[line.find(LOCAL_STR) + len(LOCAL_STR) :].strip()
        print("---")
        print(f"Svelte server running! Open {host} in a web browser!")
        print("---")
        print()

    @app.route("/")
    def send_to_svelte_server():
        return "This is the backend (running in debug mode). The frontend is at <a href='http://localhost:5173'>http://localhost:5173</a>."

    app.run(debug=True)
