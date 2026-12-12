"""All on-screen texts (French). Edit here, not in the code."""

VOLUME_SCREEN = ("Réglage du volume sonore\n\n"
                 "Vous allez entendre un bip.\n"
                 "Ajustez le volume de votre appareil à un niveau confortable.\n\n"
                 "Barre d'espace : réécouter le bip\n"
                 "Entrée : continuer")

GENERAL_INTRO = ("Dans cette expérience, des stimuli vous seront présentés "
                 "sous trois modalités : audio, vidéo et audiovisuelle.\n\n"
                 "Après chaque essai, vous devrez indiquer si les stimuli "
                 "ont été présentés simultanément ou non.\n\n"
                 "Il y a {n_blocks} blocs ({n_trials} essais par bloc), "
                 "précédés de quelques essais d'entraînement.")

QUESTION = "Les stimuli ont-ils été présentés simultanément ou non ?"

ANSWER_YES = "OUI, simultanément"
ANSWER_NO = "NON, pas simultanément"

BLOCK_TEXTS = {
    "audio": ("BLOC AUDIO", "Dans ce bloc, vous entendrez uniquement les stimuli sonores."),
    "video": ("BLOC VIDÉO", "Dans ce bloc, vous verrez uniquement les stimuli visuels."),
    "audiovisual": ("BLOC AUDIOVISUEL", "Dans ce bloc, vous verrez et entendrez les stimuli."),
}

PRACTICE_INTRO = ("ENTRAÎNEMENT\n\n"
                  "Vous allez effectuer {n} essais d'entraînement.\n\n"
                  "Après chaque essai, indiquez si les stimuli ont été "
                  "présentés simultanément ou non.")

PRACTICE_END = ("Fin de l'entraînement.\n\n"
                "Les essais expérimentaux vont commencer.")

FEEDBACK_OK = "Correct"
FEEDBACK_KO = "Incorrect"

BREAK = ("Pause\n\n"
         "{done} essais sur {total} effectués dans ce bloc.\n"
         "Prenez le temps dont vous avez besoin.")

BLOCK_END = "Fin du bloc {i} sur {n}.\n\nPrenez une courte pause."

THE_END = "Merci pour votre participation !\n\nL'expérience est terminée."

SPACE_CONTINUE = "Pressez la barre d'espace pour continuer"
