# Run the AI agents exercise on Windows

The exercise runs in Docker. On Windows, use Ubuntu in WSL 2 with Docker Desktop's WSL integration enabled.

## Prerequisites

1. In PowerShell opened as Administrator, install Ubuntu for WSL:

   ```powershell
   wsl --install -d Ubuntu
   ```

   Restart Windows if prompted, then launch Ubuntu and finish its first-time setup.
2. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/).
3. In Docker Desktop, enable the WSL 2 engine and enable integration for the Ubuntu distribution under **Settings > Resources > WSL Integration**.
4. In Ubuntu, verify Docker is available:

   ```bash
   docker version
   docker compose version
   ```

Allow about 4 GB of free disk space. The lab uses a scripted model, so it needs no API key or Python installation on Windows.

## Start the lab

In Ubuntu, change to the `lessons/285/lab` directory in your tutorials checkout. If the checkout is on the Windows `C:` drive, access it under `/mnt/c/` (for example, `C:\work\tutorials` maps to `/mnt/c/work/tutorials`).

```bash
cd /path/to/tutorials/lessons/285/lab
docker compose up -d --build --wait
```

The initial image build can take a few minutes. To run the invoice example:

```bash
docker compose exec -T lab python agent_by_hand.py loop
```

Run the crash-and-recovery steps in the [exercise instructions](https://antonputra.com/exercises/ai-agents/). Run their commands from this same `lab` directory in Ubuntu; the kill script depends on Docker being available in WSL.

## Stop or remove the lab

Stop the containers and keep the lab data:

```bash
docker compose down
```

To remove the containers, database volumes, and locally built image after finishing:

```bash
docker compose down -v --rmi local
```
