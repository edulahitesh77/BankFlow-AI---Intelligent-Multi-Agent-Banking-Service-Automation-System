# Run BankFlow on a Mac

With Docker Desktop running, open Terminal in the repository or extracted project folder.

```bash
bash start_mac.command
```

With Python 3.10+ installed, open the printed localhost URL and select the staff portal. Use `demo_supervisor` with the private `DEMO_SUPERVISOR_PASSWORD` to run the [guided lessons](docs/ACADEMIC_DEMONSTRATION_GUIDE.md).

Stop with `docker compose stop`. Resume with `docker compose up -d`. Keep the same directory name, volumes, `.env` and `.phase11`. [Deployment](DEPLOYMENT.md) explains port conflicts, local certificates, recovery and Windows commands.
