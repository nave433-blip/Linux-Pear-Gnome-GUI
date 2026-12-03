# Homebrew (Linuxbrew) formula for Pear Shell.
#
# Constraints, honestly:
# - Head-only formula: there is no tagged release tarball yet, so this
#   builds from git HEAD. A stable `url` + `sha256` can replace `head`
#   once a v6.0.0 tag/release exists.
# - The repo is private: `brew install` from a tap needs the tap (and
#   this repo) reachable with your GitHub auth, or the repo made
#   public. Unauthenticated installs require a public repo.
# - GTK3/gtk-layer-shell Python bindings come from your distro
#   (apt: python3-gi gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1);
#   Homebrew does not provide the system GI typelibs Pear Shell needs.
class LinuxPearGnomeGui < Formula
  desc "Liquid-glass Wayland desktop shell (GTK3 + gtk-layer-shell)"
  homepage "https://github.com/nave433-blip/Linux-Pear-Gnome-GUI"
  license :cannot_represent # private project, all rights reserved
  head "https://github.com/nave433-blip/Linux-Pear-Gnome-GUI.git", branch: "main"

  depends_on "python@3.12"

  def install
    libexec.install "pear_shell.py", "pear_telemetry.py", "shell", "assets", "theme"
    (bin/"pear-shell").write <<~EOS
      #!/bin/bash
      exec python3 "#{libexec}/pear_shell.py" "$@"
    EOS
  end

  def caveats
    <<~EOS
      Pear Shell needs system GTK3 + gtk-layer-shell Python bindings:
        sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1
      It runs inside a Wayland session with layer-shell support.
      Autostart is not configured by Homebrew; see docs/INSTALL.md.
    EOS
  end

  test do
    assert_predicate libexec/"pear_shell.py", :exist?
    system "python3", "-m", "py_compile", libexec/"pear_telemetry.py"
  end
end
