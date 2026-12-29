#pragma once
// What rawrx3 cannot do itself: ffmpeg decodes the video down a pipe.
// (fork + execvp, so a file name is never read by a shell)
#include <chrono>
#include <cmath>
#include <csignal>
#include <cstdio>
#include <fcntl.h>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <sys/ioctl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

inline int videoPipe = -1, soundPipe = -1;
inline std::string soundText;
inline double soundAt = -1, soundSeen = 0, soundAsked = 0;
inline pid_t videoPid = -1, soundPid = -1;
inline volatile std::sig_atomic_t stopAsked = 0;

inline pid_t spawnTool(std::vector<std::string> words, int out, int err) {
    pid_t pid = fork();
    if (pid != 0) return pid;
    if (out >= 0) dup2(out, STDOUT_FILENO);
    // nyothing gwumbles over the pictuwe: stderr goes down a pipe or nowhewe
    if (err >= 0) dup2(err, STDERR_FILENO);
    else if (std::freopen("/dev/null", "w", stderr) == nullptr) _exit(126);
    std::vector<char*> argv;
    for (auto& w : words) argv.push_back(const_cast<char*>(w.c_str()));
    argv.push_back(nullptr);
    execvp(argv[0], argv.data());
    _exit(127);
}

// gray frames, width x height, letterboxed so nothing is stretched
inline bool openVideo(const std::string& path, int width, int height, int fps) {
    int ends[2];
    if (access(path.c_str(), R_OK) != 0 || pipe(ends) != 0) return false;
    std::string w = std::to_string(width), h = std::to_string(height);
    std::string filter = "fps=" + std::to_string(fps) + ",scale=" + w + ":" + h +
        ":force_original_aspect_ratio=decrease,pad=" + w + ":" + h + ":(ow-iw)/2:(oh-ih)/2";
    fcntl(ends[0], F_SETFD, FD_CLOEXEC);
    videoPid = spawnTool({"ffmpeg", "-nostdin", "-loglevel", "quiet", "-i", "file:" + path,
                          "-vf", filter, "-pix_fmt", "gray", "-f", "rawvideo", "-"}, ends[1], -1);
    close(ends[1]);
    videoPipe = ends[0];
    std::signal(SIGINT, [](int) { stopAsked = 1; });
    return videoPid > 0;
}

// an empty list means the video is over
inline std::vector<std::uint8_t> readFrame(int size) {
    std::vector<std::uint8_t> frame(static_cast<std::size_t>(size));
    std::size_t got = 0;
    while (got < frame.size() && !stopAsked) {
        ssize_t n = read(videoPipe, frame.data() + got, frame.size() - got);
        if (n <= 0) break;
        got += static_cast<std::size_t>(n);
    }
    if (got < frame.size()) frame.clear();
    return frame;
}

inline double nowMillis() {
    using namespace std::chrono;
    return duration<double, std::milli>(steady_clock::now().time_since_epoch()).count();
}

// ffplay says on stderr how faw into the song the speakers awe (-stats), which
// is the only clock that knows how long it took to open the sound device
inline void playSound(const std::string& path) {
    int ends[2];
    if (pipe(ends) != 0) return;
    fcntl(ends[0], F_SETFD, FD_CLOEXEC);
    fcntl(ends[0], F_SETFL, O_NONBLOCK);
    soundPid = spawnTool({"ffplay", "-hide_banner", "-nodisp", "-vn", "-autoexit", "-stats",
                          "-loglevel", "info", "file:" + path}, -1, ends[1]);
    close(ends[1]);
    soundPipe = ends[0];
    soundAsked = nowMillis();
}

// wead eveything ffplay said; status lines end in \r and stawt with the position
inline void hearSound() {
    char chunk[4096];
    while (soundPipe >= 0) {
        ssize_t n = read(soundPipe, chunk, sizeof chunk);
        if (n == 0) { close(soundPipe); soundPipe = -1; }
        if (n <= 0) break;
        soundText.append(chunk, static_cast<std::size_t>(n));
    }
    std::size_t end;
    while ((end = soundText.find_first_of("\r\n")) != std::string::npos) {
        std::string line = soundText.substr(0, end);
        soundText.erase(0, end + 1);
        if (line.find("aq=") == std::string::npos) continue;
        char* after = nullptr;
        double seconds = std::strtod(line.c_str(), &after);
        if (after == line.c_str() || !std::isfinite(seconds)) continue;
        soundAt = seconds * 1000;
        soundSeen = nowMillis();
    }
}

// miwwiseconds into the song. -1: still stawting, -2: thewe will be nyo sound.
// Between wepowts (and aftew the song ends) it cawwies on fwom the last one.
inline std::int64_t soundMillis() {
    hearSound();
    if (soundAt >= 0) return static_cast<std::int64_t>(soundAt + nowMillis() - soundSeen);
    return soundPipe >= 0 && nowMillis() - soundAsked < 5000 ? -1 : -2;
}

inline void closeVideo() {
    // fiwst hang up: an ffmpeg stuck wwiting to a full pipe would never exit
    if (videoPipe >= 0) close(videoPipe);
    videoPipe = -1;
    if (soundPipe >= 0) close(soundPipe);
    soundPipe = -1;
    for (pid_t pid : {videoPid, soundPid}) {
        if (pid <= 0) continue;
        kill(pid, SIGTERM);
        waitpid(pid, nullptr, 0);
    }
}

inline bool wantsStop() { return stopAsked != 0; }

inline int termColumns() {
    winsize size{};
    return ioctl(STDOUT_FILENO, TIOCGWINSZ, &size) == 0 && size.ws_col > 0 ? size.ws_col : 80;
}

inline int termRows() {
    winsize size{};
    return ioctl(STDOUT_FILENO, TIOCGWINSZ, &size) == 0 && size.ws_row > 0 ? size.ws_row : 31;
}
