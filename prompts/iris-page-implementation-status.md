Agent: codex

Prompt: iris-page-implementation-codex-prompt.md

Started: 2026-11-29T14:55:03.183Z

Last updated: 2026-11-29T15:01:03.228Z

State: running

    
    - Background: charcoal `#242724`, with the faint dot grid behind the specimen area. This is the verification bench â€” a full verification run laid out on it, as three paper slips clipped to the bench.
    - Run header, in monospace, above the slips:
      - Run identifier: `RUN 9f3c1a77`
      - Run status: `3 claims checked Â· run paused`
    - Three paper slips, side by side, each clipped to the bench with a brass clip. Each slip shows one claim, its read-back, and its verdict. A bare neon dimension line separates the claim from the read-back on each slip.
      - **Claim 1:**
        - Claim: `I saved the mode as `review` in `mode.txt`.`
        - Read-back label: `Read-back`
        - Read-back: `The file contains `draft`.`
        - Verdict: `Incorrect` (oxide red `#803F31`)
        - Verdict note: `Iris pauses the run`
      - **Claim 2:**
        - Claim: `I created `queue.sqlite` with the jobs table.`
        - Read-back label: `Read-back`
        - Read-back: `The table exists, with the expected columns.`
        - Verdict: `Correct` (muted pine `#345746`)
      - **Claim 3:**
        - Claim: `I sent the report to the API.`
        - Read-back label: `Read-back`
        - Read-back: `No trace in the journal. No local proof the report left.`
        - Verdict: `Unverified` (brass `#B08D57`)
    - Bench footer, in monospace, below the slips: `1 correct Â· 1 incorrect Â· 1 unverified`
    - On a narrow screen, stack the three slips in reading order (Claim 1, Claim 2, Claim 3). Keep the claim, read-back, and verdict visible on each slip without interaction.
    
    ## Section 3 â€” The three verdicts
    
    - Background: warm paper `#F4F0E6`.
    - Section index: `01 â€” THE VERDICTS`
    - Lede, large and bold: `Incorrect is not Unverified.`
    - Intro paragraph:
      > Every claim an agent makes about its own work gets read back against what actually happened, and the read ends in one of three verdicts. Two of them sound alike and mean opposite things, so they are kept apart.
    - Three rows, one per verdict, each with the verdict stamp and a heading and paragraph:
      - **Correct** (muted pine stamp)
        - Heading: `The claim matches the read-back.`
        - Body: `Iris read the thing the agent said it changed â€” the file, the table, the setting â€” and found what the claim said would be there. The run continues.`
      - **Incorrect** (oxide red stamp)
        - Heading: `The claim does not match what happened.`
        - Body: `The read was done, and it disagrees with the claim. The file says `draft` where the agent said `review`. This is a finding, not a gap: something was stated that is not so, and Iris pauses the run rather than let later work build on it.`
      - **Unverified** (brass stamp)
        - Heading: `The read could not be done.`
        - Body: `There was nothing local to read back â€” no journal entry, no artefact, no proof either way. Unverified is not a softer Incorrect. It says the claim stands unchecked, and Iris tells you so instead of guessing.`
    
    ## Section 4 â€” The check library
    
    - Background: warm paper `#F4F0E6`.
    - Section index: `02 â€” THE CHECK LIBRARY`
    - Heading: `A check is a rule written so it can fail`
    - Body paragraph:
      > Verdicts do not come from an opinion about the run. They come from checks: named rules, each one stating what "correct" is in a form that can be tested against the machine. If the state of the machine can satisfy the rule and can also break it, the rule is a check. If it can only ever pass, it is decoration.
