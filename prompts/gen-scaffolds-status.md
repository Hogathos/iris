Agent: muse

Prompt: gen-scaffolds-prompt.md

Started: 2026-12-03T11:30:35.636Z

Last updated: 2026-12-03T11:30:39.428Z

State: failed

    Move-Item : Cannot create a file when that file already exists.
    At C:\Users\Quant\AppData\Local\Programs\muse\.muse-launcher.ps1:441 char:3
    +   Move-Item -LiteralPath $temporary -Destination $Path -Force
    +   ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
        + CategoryInfo          : WriteError: (C:\Users\Quant\...date-checked-at:FileInfo) [Move-Item], IOException
        + FullyQualifiedErrorId : MoveFileInfoItemIOError,Microsoft.PowerShell.Commands.MoveItemCommand
     
