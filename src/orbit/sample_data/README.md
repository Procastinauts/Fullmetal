# Bundled demonstration data

`chimera.csv` is restored unchanged from Fullmetal commit `dc11894a8ca53f6323f7160fab76ea72ba19e01f`, path `mark1/dataset_sample/chimera.csv`. The `clifffinish` source referenced this sample but did not include it.

930 rows, 575 participant IDs, 347 distinct descriptions; Work/Study/Reading/Meeting/Composing. Descriptions include synthetic/outcome-revealing examples. The construction linking descriptions with behavioural rows is not supplied. Do not describe these rows as verified real observations or use their scores as evidence of effectiveness. No Project_ID is supplied, so the project adjustment initializes only after suitable project observations exist.

User observations are stored separately in the local database and exported explicitly for recalibration. Newest confirmed labels take precedence when deduplicating descriptions. New observations use `Source=observed_start_delay_proxy`; start delay is not a causal procrastination measure.
