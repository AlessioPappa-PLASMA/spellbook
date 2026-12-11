#!/bin/bash
# Slurm job for the 2D DNS (256 cores, about 48 h per run of 20 000 iterations on a Tier-1 machine).
# Replace <project> by your allocation; load the modules of your YALES2 installation.
#SBATCH --job-name=TD_2D_DNS_REF
#SBATCH --output=%j_%x.out
#SBATCH --partition=batch
#SBATCH --ntasks=256
#SBATCH --mem-per-cpu=1920M
#SBATCH --time=48:00:00
#SBATCH --account=<project>

# module load <your YALES2 environment>
echo "job $SLURM_JOB_ID on $SLURM_JOB_NODELIST, $SLURM_NTASKS tasks"; date
make -j
mpirun ./TD_2D_DNS > log
date
