  var timers = [];
  function reset() {
    timers.forEach(clearTimeout);
    timers = [];
    ["left-written", "left-intent", "left-unwritten", "right-understood", "right-missed", "right-zero", "left-behind-label"].forEach(function (id) {
      document.getElementById(id).classList.remove("show");
    });
    document.getElementById("left-unwritten").classList.remove("dimmed");
    var pulse = document.getElementById("pulse");
    pulse.setAttribute("opacity", "0");
    pulse.setAttribute("cx", "392");
  }
  function play() {
    reset();
    timers.push(setTimeout(function () { document.getElementById("left-written").classList.add("show"); }, 200));
    timers.push(setTimeout(function () { document.getElementById("left-intent").classList.add("show"); }, 700));
    timers.push(setTimeout(function () { document.getElementById("left-unwritten").classList.add("show"); }, 1200));
    timers.push(setTimeout(function () {
      var pulse = document.getElementById("pulse");
      pulse.setAttribute("opacity", "1");
      document.getElementById("pulse-anim").beginElement();
    }, 1900));
    timers.push(setTimeout(function () { document.getElementById("right-understood").classList.add("show"); }, 3000));
    timers.push(setTimeout(function () { document.getElementById("right-missed").classList.add("show"); }, 3500));
    timers.push(setTimeout(function () { document.getElementById("right-zero").classList.add("show"); }, 4000));
    timers.push(setTimeout(function () {
      document.getElementById("left-unwritten").classList.add("dimmed");
      document.getElementById("left-behind-label").classList.add("show");
    }, 4500));
  }
  document.getElementById("replay").addEventListener("click", play);
  play();
