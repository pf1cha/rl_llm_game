# Tango - Robot Intern Arena

It is a game where a robot completes various office tasks while managing its battery. Different LLM models or Reinforcement Learning (RL) algorithms control the robot. 

The office is a fixed 10x10 grid. Tasks are:
* document delivery
* clearning floor
* printer repair
* coffee delivery

The project was implemented with the help of AI coding agents. AI coding agents wrote the project's backend and frontend. Meanwhile, I did my part with an LLM prompt, made sure it worked in the game and implemented tabular Q-learning and DQN. 

## Project Goal

The goal of the project is to implement diffent types of RL algorithms and compare them between each other and also with different LLM agents. 

## Main Features

* A browser UI with automatic runs, manual task runs, and two robot runs at teh same time.
* Configurable LLM policies.
* Run history, results and leaderboards, and saved action replays.

![The parallel run for two agents](images/image_of_working_robots.png)

At this moment, only tabular Q-learning and LLM agents are implmeneted in the programme.

## Installation and Setup

### Requirements

- Python 3.11 or newer
- Git
- Docker Desktop with Docker Compose, if you want to use the container setup
- A modern web browser

The frontend is served as static files and does not need Node.js or a separate build step.

### Create a local Python environment

From the repository root, create a virtual environment and install the project with its RL and test dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[rl,test]"
```

On Linux or macOS, use:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[rl,test]'
```

The `rl` extra installs Gymnasium, NumPy, Stable-Baselines3, and TensorBoard for RL training. If you only need the web application and do not need RL training or tests, install with `pip install -e .` instead.

### Local configuration

Copy `.env.example` to `.env` if you need to configure model providers or database settings. Keep API keys in `.env`; do not commit that file. Without a `DATABASE_URL`, the application uses SQLite at `runs/arena.db`. LLM providers and trained model checkpoints are optional; configure them separately before selecting those agents.

### Docker setup

Docker Compose is configured to run PostgreSQL, the Python backend, and the static frontend. It requires Docker Desktop (or Docker Engine with Compose) and uses the `models/` and `configs/` folders for local configuration and checkpoints.

On Windows, start the local server with `./start.ps1 -Mode Local -Install`. On Linux or macOS, use `sh start.sh local`. Both commands install the project and its RL dependencies when creating a new virtual environment, then serve the app at `http://127.0.0.1:8000` by default. To use Docker Compose instead, run `./start.ps1` on Windows or `sh start.sh` on Linux/macOS; the site is served at `http://localhost:8080`. The local port can be changed with `-Port` in PowerShell or the `PORT` environment variable on Linux/macOS.

The Docker backend installs the base application dependencies. Local SB3 checkpoint loading requires the optional RL dependencies, so use the local setup for PPO, DQN, or A2C checkpoints unless you add the `rl` extra to the backend image.


## LLM Agent Configuration



## Training and Evaluation



## Demonstration

Here is a short video demonstrating how the simulation looks:

<p align="center">
  <img src="images/llm_showcase.gif" width="900" alt="Demonstration of simulation">
</p>

## Results and Analytics

For comparisson between DeepSeek and tabular Q-learning was used this configuration:

| Setting | Value |
|---|---:|
| Mode | `battle` |
| Seed | `11` |
| Scheduled tasks | `15` |
| Horizon | `600` ticks |
| Arrival rate | `0.08` |

The simulation ended with 
<p alight="center">
  <img src="images/results_of_run/final_resutls_of_run.png" width="900" alt="Finished simulation">
</p>

Q-Learning Intern finished with a higher score (154.51 versus 138.77) and completed one more task (14/15 versus 13/15). The next graphs illustrate the cumulative score for both agents.



![Comulative score over time](images/results_of_run/score.png)



From the graph, we can see that both agents performed similarly during the first ~90 ticks. After that, Q-Learning showed better results. However, at around tick 225, DeepSeek began to take the lead. Nevertheless, towards the end of the simulation, it missed two task deadlines, resulting in additional penalties for the agent. The total reward difference was around 15 points, with the outcome being decided at the end of the simulation.



![Task timeline](images/results_of_run/tasks.png)



We can see that Q-learning failed to do only one task in the middle of the work. Meanwhile, DeepSeek had a poor ending and failed to do both last tasks. From the graph, we can see that DeepSeek performed tasks strictly in order of appearance. That results in the failure of both tasks at the end. Q-learning took tasks out of order.



Another important aspect of our environment is battery management. The next figure shows it.



![Management of battery](images/results_of_run/battery.png)



DeepSeek charged 28 ticks in 3 charging sessions, while Q-Learning charged one fewer tick (27 ticks) in 5 sessions. Also, DeepSeek allowed its robot's battery to run down to 9%, 18% and 12%. Q-learning never allowed it to drop below 24%. 





## Future Improvements

Implement the following things:

* DQN (in process)

* PPO

* try other available LLM agents like Kimi K3.1 Pro and GLM 5.4



Future research ideas:

* Run with multiple different seeds, combine graphs and make results based on that. Not only one seed.

* compare different RL algorithms and LLM agents with different environemnt, that they have not seen before that. 

* From batter level graph we can see that each charing session waits until battery reachs the 100%. Meanwhile, it costs the opportunity to finish the delivery task #13 for DeepSeek. Maybe try to change different prompt strategies for LLM agents and understand which performs better.  

