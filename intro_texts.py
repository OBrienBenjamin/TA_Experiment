"""All on-screen texts (French). Edit here, not in the code."""

# Example clip shown in the introduction of each block (normal speed, no slow motion).
# By default the file <EXAMPLE_ID>_Top of the block's folder is used.
# To use your own example instead, put media/Volume/example_audio.*, example_video.* or
# example_audiovisual.* (wav for audio, mp4 otherwise); it then takes priority.
EXAMPLE_ID = 0
EXAMPLE_VOLUME_STEMS = {"audio": "75_Top_exampleaudio", "video": "75_Top_examplevideo",
                        "audiovisual": "75_Top_exampleaudiovisual"}

BLOCK_INTRO_ORDER = ["audio", "video", "audiovisual"]

QUESTION = ('Selon vous, quelle paire de stimuli\nsaccorde le mieux \?')

CHOICE_LABELS = {1: "le PREMIER", 2: "le DEUXIÈME"}

VOLUME_SCREEN = ("Réglage du volume sonore\n\n"
                 "Vous allez entendre un bip.\n"
                 "Ajustez le volume de votre appareil à un niveau confortable.\n\n"
                 "Barre d'espace : réécouter le bip\n"
                 "Entrée : continuer")

GENERAL_INTRO = ("Dans cette expérience, vous verrez et/ou entendrez une paire de stimuli, "
                 "présentés sous trois formats : audio, vidéo et audiovisuel.\n\n "
                 "À chaque essai, on vous montrera deux paires de stimuli, l’une après l’autre. "
                 "Il vous sera demandé d’identifier celle qui présente la meilleure synchronisation temporelle.\n\n"
                 "L’expérience se compose de {n_blocks} blocs de {n_trials} essais ,"
                 "chacun précédé d’une séance d’entraînement. ")

BLOCK_TEXTS = {
    "audio": ("MODALITÉ AUDIO",
              "Dans ce bloc, vous entendrez uniquement la bande sonore des services (sans image)."),
    "video": ("MODALITÉ VIDÉO",
              "Dans ce bloc, vous verrez uniquement les images des services (sans son)."),
    "audiovisual": ("MODALITÉ AUDIOVISUELLE",
                    "Dans ce bloc, vous verrez et entendrez les services (image et son)."),
}

EXAMPLE_PROMPT = "Pressez la barre d'espace pour voir/écouter l'exemple"
EXAMPLE_REPLAY = ("Barre d'espace : réécouter / revoir l'exemple\n"
                  "Entrée : passer à la suite")

_PAGE_ANSWER = ("Si vous pensez que c'est le service 1, tapez 1.\n\n"
                "Si vous pensez que c'est le service 2, tapez 2.")

INSTRUCTIONS = [
    ("PHASE ENTRAINEMENT\n\n"
     "Pour chaque essai, deux services vous seront successivement présentés.\n\n"
     "Après avoir visionné le second service,\nvous devrez dire lequel des deux présentait\n"
     "la meilleure synchronisation temporelle. \n"),
    _PAGE_ANSWER,
]

SPACE_CONTINUE = "Pressez la barre d'espace pour continuer"
SPACE_START = "Pressez la barre d'espace pour commencer"

PRACTICE_START = ("PHASE EXPERIMENTALE\n\nBloc {i} sur {n}.\n\n"
                  "Commencez par un entraînement pour vous familiariser avec la tâche. "
                  "Il ne fait pas partie du test.\n\n"
                  "Après au moins {min} essais, vous pourrez passer aux essais expérimentaux.\n\n"
                  "Appuyez sur la barre d'espace pour commencer l'entraînement.")
PRACTICE_MORE = ("{done} essais d'entraînement effectués.\n\n"
                 "Pour faire un autre essai d'entraînement,\nappuyez sur la barre d'espace.\n\n"
                 "Pour passer aux essais expérimentaux,\nappuyez sur Entrée.")
PRACTICE_END = ("L'entraînement est terminé.\n\nLa série de tests commence maintenant.\n\n"
                "Appuyez sur la barre d'espace pour continuer.")
BLOCK_START = "PHASE EXPÉRIMENTALE\n\nBloc {i} sur {n}.\n\nAppuyez sur la barre d'espace pour commencer."
BLOCK_END = ("Le bloc {i} sur {n} est terminé.\n\n"
             "Faites une petite pause. Appuyez sur la barre d'espace pour continuer.")
THE_END = "L'expérience est terminée. Merci ! Appuyez sur la barre d'espace pour quitter."

SLIDER_QUESTION = ("Sur quel sens vous êtes-vous le plus appuyé(e)\n"
                   "pour effectuer vos jugements ?")
SLIDER_LEFT = "Audio"
SLIDER_RIGHT = "Visuel"
SLIDER_HINT = "Flèches gauche / droite ou souris pour déplacer le curseur.   Entrée pour valider."
