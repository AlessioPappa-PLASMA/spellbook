#!/bin/bash
# Slurm job for the 2D burner LES (64 cores is a reasonable start).
# Replace <project> by your allocation; load the modules of your YALES2 installation.
#SBATCH --job-name=2D_BURNER
#SBATCH --output=%j_%x.out
#SBATCH --partition=batch
#SBATCH --ntasks=64
#SBATCH --mem-per-cpu=1920M
#SBATCH --time=24:00:00
#SBATCH --account=<project>

# module load <your YALES2 environment>
echo "job $SLURM_JOB_ID on $SLURM_JOB_NODELIST, $SLURM_NTASKS tasks"; date
make -j
mpirun ./2D_BURNER > log
date
