# AI RPG
A very simple AI battle RPG as a proof of concept

## QuickStart
Run the game by cloning the repository and running 

### Prerequsites 
- Python 3.11+
- Ollama (and 1 model pulled)

### Installation
```bash
git clone https://github.com/Priestytheplushie/AI-RPG
cd AI-RPG
pip install -r requirements.txt
python main.py
```

## Features
This is a pretty simple RPG, it borrows mechanics from [Corrupted-Shadows-Legacy](https://github.com/Priestytheplushie/Corrupted-Shadows-Legacy) and is mainly a proof of concept rather than a full game. Currently we have:
- Inventory System
- AI powered by ollama 
- 10+ Items 
- Pre-battle Item Shop
- Basic Battle Loop
Unfortunately, no new features will be added as this was some weekend project, and a proof of concept, but I do plan on making a remade Corrupted Shadows at some point. 

## Other Info
The project was tested with a very small model, `llama3:2.5b`, so results could be better with a stronger model, this project is formatted using black, so if you modify the code you should run `black .` to keep it formatted, and also the game's kinda buggy, but thats ok, its a proof of concept. 

## License
This project is licensed under the GPLv3 License, for more info, check the [License](LICENSE) file. 
