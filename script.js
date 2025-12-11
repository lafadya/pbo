if (audio) {
    if ("{{ player.status }}" === "PLAY" && "{{ lagu_player.id }}" === "{{ lagu.id }}") {
        audio.play();
    } else {
        audio.pause();
    }
}
