# Cheat sheets

!!! note "Generic paths"
    Replace `<user>`, `<project>`, `<cluster>` with your own values.

## Bash

| Command | Effect |
|---|---|
| `cd <dir>` | change directory |
| `pwd` | print working directory |
| `ls -lh` | list with human-readable sizes |
| `cp file dest / cp -r dir dest` | copy a file / a directory |
| `mv src dest` | move or rename |
| `mkdir <dir>` | create a directory |
| `rm file / rm -r dir` | delete (permanent!) |
| `diff a b` | compare two files |
| `grep "pattern" file` | search text in a file |
| `head / tail file` | beginning / end of a file |
| `tail -f log` | follow a log live |
| `tar -zcvf name.tar.gz name` | compress |
| `tar -zxvf name.tar.gz` | extract |
| `locate <name>` | find a file |
| `source ~/.bashrc` | reload the configuration |
| `mpirun -np <ncpu> <exe> > log &` | run a parallel job in the background |

## Vim

| Command | Effect |
|---|---|
| `i / Esc` | enter / leave insert mode |
| `/pattern` | search |
| `dd` | delete the line |
| `Shift+D` | delete to the end of the line |
| `gg / Shift+G` | top / bottom of the file |
| `u` | undo |
| `:w / :q / :wq / :q!` | write / quit / both / quit without saving |
| `Ctrl+V then Shift+I then Esc Esc` | block (column) editing |

## SLURM (clusters)

| Command | Effect |
|---|---|
| `sbatch job.run` | submit a job |
| `scancel <jobid>` | cancel a job |
| `squeue -u <user> / squeue -n <jobname>` | job status |
| `get_slurm_quota` | remaining CPU hours (Lucia) |
| `mmlsquota -u <user> --block-size g ess:home` | home quota (GPFS) |
| `mmlsquota -g <project> --block-size g ess:scratch` | project scratch quota |

## File transfer

| Command | Effect |
|---|---|
| `rsync -rP <cluster>:/path/to/scratch/<user>/file .` | download (resumes after interruption) |
| `rsync -rP file <cluster>:/path/to/scratch/<user>/dir/` | upload |

## CECI SSH keys

| Command | Effect |
|---|---|
| `https://login.ceci-hpc.be/init/` | renew the account / key |
| `chmod 600 ~/.ssh/id_rsa.ceci ~/.ssh/config` | permissions of the new key |
| `ssh-keygen -yf ~/.ssh/id_rsa.ceci > ~/.ssh/id_rsa.ceci.pub` | regenerate the public key |

## Cantera

| Command | Effect |
|---|---|
| `python -c 'import cantera as ct; print(ct.get_data_directories())'` | directories where Cantera looks for mechanisms |
| `python -c 'import cantera as ct; print(ct.list_data_files())'` | available mechanisms |
| `ctml2yaml mech.xml mech.yaml` | convert XML (Cantera 2.x) → YAML (3.x) |
| `for f in *.xml; do ctml2yaml "$f" "${f%.xml}.yaml"; done` | convert a whole directory |
| `ck2yaml --input=mech.inp --thermo=thermo.dat --transport=tran.dat --output=mech.yaml` | CHEMKIN → YAML |
| `gas = ct.Solution('mech.yaml'); print(gas.n_species, gas.n_reactions)` | check that a mechanism loads |

## Git

| Command | Effect |
|---|---|
| `git clone <url>` | get a copy of a repository |
| `git status` | what changed since the last commit |
| `git add <file> && git commit -m "message"` | record a change |
| `git pull / git push` | receive / send commits |
| `git log --oneline -20` | last 20 commits |
| `git diff` | uncommitted changes |
| `git checkout -b <branch>` | start a new branch |
| `git stash / git stash pop` | put work aside / bring it back |

## ParaView

| Command | Effect |
|---|---|
| `pvpython script.py` | run a ParaView Python script without GUI |
| `pvbatch --mpi script.py` | same in parallel on a cluster |
| `View > Python Shell > Trace` | record GUI actions as Python |

## LaTeX

| Command | Effect |
|---|---|
| `lualatex spellbook && biber spellbook && lualatex spellbook` | compile this book |
| `latexmk -lualatex spellbook` | compile with automatic reruns |
