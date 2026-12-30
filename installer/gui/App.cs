// 安装器界面（外观沿用红警3 配音安装器）
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;

namespace CNVoice
{
    class App
    {
        const string Xaml = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation'
        xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
        Title='红色警戒2 中文配音' Width='900' Height='620' WindowStyle='None' AllowsTransparency='True'
        Background='Transparent' ResizeMode='NoResize' WindowStartupLocation='CenterScreen'
        FontFamily='Microsoft YaHei UI' TextOptions.TextFormattingMode='Display'>
  <Window.Resources>
    <SolidColorBrush x:Key='Red' Color='#D7262E'/>
    <SolidColorBrush x:Key='Fg' Color='#ECEEF1'/>
    <SolidColorBrush x:Key='Dim' Color='#8A9099'/>
    <Style TargetType='CheckBox'>
      <Setter Property='Foreground' Value='{StaticResource Fg}'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='CheckBox'>
            <Grid Background='Transparent'>
              <Grid.ColumnDefinitions><ColumnDefinition Width='Auto'/><ColumnDefinition/></Grid.ColumnDefinitions>
              <Border x:Name='box' Width='20' Height='20' CornerRadius='4' BorderThickness='1.5' BorderBrush='#4A505A' Background='#1C1F24' VerticalAlignment='Top' Margin='0,2,12,0'>
                <Path x:Name='tick' Data='M4,10 L8.5,14 L16,5.5' Stroke='White' StrokeThickness='2.2' StrokeStartLineCap='Round' StrokeEndLineCap='Round' Visibility='Collapsed'/>
              </Border>
              <ContentPresenter Grid.Column='1'/>
            </Grid>
            <ControlTemplate.Triggers>
              <Trigger Property='IsChecked' Value='True'>
                <Setter TargetName='box' Property='Background' Value='#D7262E'/>
                <Setter TargetName='box' Property='BorderBrush' Value='#D7262E'/>
                <Setter TargetName='tick' Property='Visibility' Value='Visible'/>
              </Trigger>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='box' Property='BorderBrush' Value='#E8484F'/>
              </Trigger>
              <Trigger Property='IsEnabled' Value='False'>
                <Setter Property='Opacity' Value='0.45'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key='Btn' TargetType='Button'>
      <Setter Property='Foreground' Value='{StaticResource Fg}'/>
      <Setter Property='Background' Value='#262A31'/>
      <Setter Property='FontSize' Value='14'/>
      <Setter Property='Height' Value='40'/>
      <Setter Property='Padding' Value='22,0'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='b' CornerRadius='6' Background='{TemplateBinding Background}' Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'><Setter TargetName='b' Property='Opacity' Value='0.85'/></Trigger>
              <Trigger Property='IsPressed' Value='True'><Setter TargetName='b' Property='Opacity' Value='0.7'/></Trigger>
              <Trigger Property='IsEnabled' Value='False'><Setter TargetName='b' Property='Opacity' Value='0.4'/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>
  <Border CornerRadius='12' BorderBrush='#2C3038' BorderThickness='1'>
    <Border.Background>
      <LinearGradientBrush StartPoint='0,0' EndPoint='1,1'>
        <GradientStop Color='#1A1D22' Offset='0'/>
        <GradientStop Color='#0F1114' Offset='1'/>
      </LinearGradientBrush>
    </Border.Background>
    <Grid>
      <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
      <!-- 顶栏 -->
      <Grid x:Name='Header' Background='Transparent' Margin='28,22,18,0'>
        <StackPanel Orientation='Horizontal'>
          <Border Width='6' Height='46' CornerRadius='3' Background='{StaticResource Red}' Margin='0,0,16,0'/>
          <StackPanel>
            <TextBlock Text='红色警戒2 · 尤里的复仇 · 中文配音' FontSize='24' FontWeight='Bold' Foreground='{StaticResource Fg}'/>
            <TextBlock x:Name='Sub' FontSize='12.5' Foreground='{StaticResource Dim}' Margin='1,4,0,0'/>
          </StackPanel>
        </StackPanel>
        <StackPanel Orientation='Horizontal' HorizontalAlignment='Right' VerticalAlignment='Top' Margin='0,7,52,0'>
          <TextBlock x:Name='Upd' Text='检查更新' FontSize='13' Foreground='#C9CDD3' Cursor='Hand'/>
        </StackPanel>
        <Button x:Name='Close' Content='✕' HorizontalAlignment='Right' VerticalAlignment='Top' Width='36' Height='32' Padding='0'
                Style='{StaticResource Btn}' Background='Transparent' FontSize='14'/>
      </Grid>
      <!-- 主体 -->
      <Grid Grid.Row='1' Margin='28,22,28,0'>
        <Grid.ColumnDefinitions><ColumnDefinition Width='300'/><ColumnDefinition Width='24'/><ColumnDefinition/></Grid.ColumnDefinitions>
        <DockPanel>
          <TextBlock DockPanel.Dock='Top' Text='游戏' FontSize='13' Foreground='{StaticResource Dim}' Margin='2,0,0,10'/>
          <StackPanel DockPanel.Dock='Bottom'>
            <TextBlock x:Name='Pick' Text='＋ 手动选择游戏目录' FontSize='13' Foreground='#C9CDD3' Cursor='Hand' Margin='4,4,0,14'/>
            <Border CornerRadius='8' Background='#16181C' BorderBrush='#24272D' BorderThickness='1' Padding='14,12'>
              <TextBlock TextWrapping='Wrap' FontSize='12' LineHeight='19' Foreground='#7D838C'>装好后正常启动游戏即可。两个游戏可以分开选。随时可以回来增减内容或全部卸载，原文件都有备份。</TextBlock>
            </Border>
          </StackPanel>
          <ScrollViewer VerticalScrollBarVisibility='Auto'><StackPanel x:Name='GameList'/></ScrollViewer>
        </DockPanel>
        <DockPanel Grid.Column='2'>
          <Grid DockPanel.Dock='Top' Margin='2,0,0,10'>
            <TextBlock Text='要安装的内容' FontSize='13' Foreground='{StaticResource Dim}'/>
            <TextBlock x:Name='All' Text='全选' HorizontalAlignment='Right' FontSize='13' Foreground='#C9CDD3' Cursor='Hand'/>
          </Grid>
          <UniformGrid x:Name='CompList' Columns='2' VerticalAlignment='Top'/>
        </DockPanel>
      </Grid>
      <!-- 底栏 -->
      <Grid Grid.Row='2' Margin='28,16,28,24'>
        <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
        <ProgressBar x:Name='Bar' Height='3' Minimum='0' Maximum='1' Foreground='{StaticResource Red}' Background='#22262C' BorderThickness='0' Margin='0,0,0,14'/>
        <Grid Grid.Row='1'>
          <TextBlock x:Name='Status' VerticalAlignment='Center' FontSize='13' Foreground='{StaticResource Dim}' TextTrimming='CharacterEllipsis' Margin='0,0,300,0'/>
          <StackPanel Orientation='Horizontal' HorizontalAlignment='Right'>
            <Button x:Name='Uninstall' Content='全部卸载' Style='{StaticResource Btn}' Margin='0,0,12,0'/>
            <Button x:Name='Install' Content='安装 / 更新' Style='{StaticResource Btn}' Background='{StaticResource Red}' FontWeight='Bold'/>
          </StackPanel>
        </Grid>
      </Grid>
    </Grid>
  </Border>
</Window>";

        Window win;
        Mod mod;
        readonly List<Game> games = new List<Game>();
        string exeDir, snapshot;
        bool busy;

        T Find<T>(string name) where T : class { return win.FindName(name) as T; }
        static SolidColorBrush Brush(string hex) { return (SolidColorBrush)new BrushConverter().ConvertFromString(hex); }

        [STAThread]
        static int Main(string[] args)
        {
            // 测试用：--dir 目录 --games ra2,yr --components all|none|unit,eva,...
            int di = Array.IndexOf(args, "--dir");
            if (di >= 0 && Array.IndexOf(args, "--update") >= 0) return CliUpdate(args[di + 1]);
            if (di >= 0) return Cli(args[di + 1], args[Array.IndexOf(args, "--games") + 1], args[Array.IndexOf(args, "--components") + 1]);
            var app = new Application();
            var a = new App();
            int si = Array.IndexOf(args, "--snapshot");
            if (si >= 0) a.snapshot = args[si + 1];
            app.DispatcherUnhandledException += (s, e) => { MessageBox.Show(e.Exception.Message, "出错了", MessageBoxButton.OK, MessageBoxImage.Error); e.Handled = true; };
            a.Start(app);
            return 0;
        }

        static int Cli(string dir, string kinds, string comps)
        {
            var mod = new Mod(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "files"));
            var want = comps == "all" ? mod.Comps.Select(c => c.Id).ToList() : comps == "none" ? new List<string>() : comps.Split(',').ToList();
            int bad = 0;
            foreach (var g in Folders.Near(dir).Where(g => kinds.Split(',').Contains(g.Kind)))
            {
                try { mod.Apply(g, want); Console.WriteLine(g.Kind + ": " + string.Join(",", mod.Installed(g))); }
                catch (Exception e) { Console.WriteLine(g.Kind + " ERROR " + e); bad++; }
                foreach (var n in mod.Notes) Console.WriteLine("NOTE " + n);
                mod.Notes.Clear();
            }
            return bad;
        }

        static int CliUpdate(string dir)                          // 测试用：--dir 目录 --update
        {
            var mod = new Mod(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "files"));
            try
            {
                var p = mod.Up.Check();
                if (p != null) mod.Up.Download(p, x => { });
                Console.WriteLine(p == null ? "package is up to date: " + mod.Up.NowBuild : "downloaded " + p.Build + " v" + p.Version);
                foreach (var g in Mod.GamesIn(dir).Where(g => mod.Behind(g))) { mod.Apply(g, mod.Installed(g)); Console.WriteLine(g.Kind + ": updated to " + mod.InstalledVersion(g) + " " + mod.InstalledBuild(g)); }
                return 0;
            }
            catch (Exception e) { Console.WriteLine("ERROR " + e.Message); return 1; }
        }

        void Start(Application app)
        {
            exeDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            var files = Path.Combine(exeDir, "files");
            if (!File.Exists(Path.Combine(files, "package.json")))
            {
                MessageBox.Show("没有找到 files 文件夹。\n请先把整个压缩包解压，再运行解压出来的安装程序（不要在压缩包里直接双击）。", "红色警戒2 中文配音", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }
            mod = new Mod(files);
            win = (Window)XamlReader.Parse(Xaml);
            if (mod.Up.Url == "") Find<TextBlock>("Upd").Visibility = Visibility.Collapsed;
            Find<TextBlock>("Upd").MouseLeftButtonDown += (s, e) => { e.Handled = true; CheckUpdates(); };
            ShowVersion();
            Find<Grid>("Header").MouseLeftButtonDown += (s, e) => { if (e.ButtonState == MouseButtonState.Pressed) win.DragMove(); };
            Find<Button>("Close").Click += (s, e) => win.Close();
            win.Closing += (s, e) => { if (busy) { e.Cancel = true; Find<TextBlock>("Status").Text = "正在处理，请等它完成再关闭"; } };
            Find<Button>("Install").Click += (s, e) => Run(false);
            Find<Button>("Uninstall").Click += (s, e) => Run(true);
            Find<TextBlock>("Pick").MouseLeftButtonUp += (s, e) => PickFolder();
            Find<TextBlock>("All").MouseLeftButtonUp += (s, e) => { bool all = mod.Comps.All(c => c.Box.IsChecked == true); foreach (var c in mod.Comps) c.Box.IsChecked = !all; };
            mod.Log = m => win.Dispatcher.BeginInvoke(new Action(() => Find<TextBlock>("Status").Text = m));
            mod.Progress = p => win.Dispatcher.BeginInvoke(new Action(() => Find<ProgressBar>("Bar").Value = p));
            foreach (var g in Mod.Find(exeDir)) AddGame(g);
            foreach (var c in mod.Comps)
            {
                var stack = new StackPanel();
                stack.Children.Add(new TextBlock { Text = c.Name, FontSize = 14.5, FontWeight = FontWeights.SemiBold, Foreground = Brush("#ECEEF1") });
                stack.Children.Add(new TextBlock { Text = c.Note, FontSize = 11.5, Foreground = Brush("#8A9099"), TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 3, 0, 0) });
                c.Box = new CheckBox { Content = stack, IsChecked = true };
                Find<System.Windows.Controls.Primitives.UniformGrid>("CompList").Children.Add(new Border { CornerRadius = new CornerRadius(8), Background = Brush("#1E2126"), BorderBrush = Brush("#2C3038"),
                    BorderThickness = new Thickness(1), Padding = new Thickness(14, 11, 12, 11), Margin = new Thickness(0, 0, 10, 10), Child = c.Box });
            }
            // 装过的话，按已装的内容预先勾选
            var had = games.SelectMany(g => mod.Installed(g)).Distinct().ToList();
            if (had.Count > 0) foreach (var c in mod.Comps) c.Box.IsChecked = had.Contains(c.Id);
            Refresh();
            if (snapshot != null)
            {
                win.ShowInTaskbar = false; win.ShowActivated = false; win.WindowStartupLocation = WindowStartupLocation.Manual; win.Left = -3000;
                win.ContentRendered += (s, e) =>
                {
                    var root = (FrameworkElement)win.Content;
                    var bmp = new System.Windows.Media.Imaging.RenderTargetBitmap((int)root.ActualWidth, (int)root.ActualHeight, 96, 96, PixelFormats.Pbgra32);
                    bmp.Render(root);
                    var enc = new System.Windows.Media.Imaging.PngBitmapEncoder();
                    enc.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(bmp));
                    using (var f = File.Create(snapshot)) enc.Save(f);
                    win.Close();
                };
            }
            app.Run(win);
        }

        void ShowVersion() { Find<TextBlock>("Sub").Text = "AI 普通话配音 · 简体中文文字 · v" + mod.Version + " · 社区非盈利作品"; }

        void AddGame(Game g)
        {
            if (games.Any(x => x.Kind == g.Kind && string.Equals(x.Dir, g.Dir, StringComparison.OrdinalIgnoreCase))) return;
            games.Add(g);
            var stack = new StackPanel();
            stack.Children.Add(new TextBlock { Text = g.Label, FontSize = 16, FontWeight = FontWeights.SemiBold, Foreground = Brush("#ECEEF1") });
            stack.Children.Add(new TextBlock { Text = g.Dir.IndexOf("steamapps", StringComparison.OrdinalIgnoreCase) >= 0 ? "Steam 版" : g.Dir, ToolTip = g.Dir, FontSize = 11.5, Foreground = Brush("#7D838C"),
                                               TextTrimming = TextTrimming.CharacterEllipsis, Margin = new Thickness(0, 4, 0, 6), MaxWidth = 220 });
            g.State = new TextBlock { FontSize = 12.5, TextWrapping = TextWrapping.Wrap, MaxWidth = 230 };
            stack.Children.Add(g.State);
            g.Box = new CheckBox { Content = stack, IsChecked = true };
            Find<StackPanel>("GameList").Children.Add(new Border { CornerRadius = new CornerRadius(8), Background = Brush("#1E2126"), BorderBrush = Brush("#2C3038"), BorderThickness = new Thickness(1),
                Padding = new Thickness(16, 14, 16, 14), Margin = new Thickness(0, 0, 0, 10), Child = g.Box });
        }

        void Refresh()
        {
            foreach (var g in games)
            {
                var have = mod.Installed(g);
                g.State.Text = have.Count == 0 ? "还没有安装" : "已装 v" + mod.InstalledVersion(g) + "：" + string.Join("、", mod.Comps.Where(c => have.Contains(c.Id)).Select(c => c.Name));
                g.State.Foreground = Brush(have.Count == 0 ? "#9AA0A8" : "#5FBF7F");
            }
            Find<TextBlock>("Status").Text = games.Count == 0 ? "没有自动找到游戏，请点左边“手动选择游戏目录”" : "勾选游戏和内容，然后点“安装 / 更新”";
        }

        void PickFolder()
        {
            using (var d = new System.Windows.Forms.FolderBrowserDialog { Description = "选择红色警戒2 的安装文件夹（里面有 ra2.mix 或 ra2md.mix）" })
            {
                if (d.ShowDialog() != System.Windows.Forms.DialogResult.OK) return;
                var found = Folders.Near(d.SelectedPath);
                if (found.Count == 0) { MessageBox.Show("这个文件夹里没有找到红色警戒2。\n\n请选游戏所在的文件夹：原版里面有 ra2.mix 和 game.exe，尤里的复仇有 ra2md.mix 和 gamemd.exe。\n不确定在哪：右键桌面上的游戏图标 → 打开文件所在的位置。", "红色警戒2 中文配音", MessageBoxButton.OK, MessageBoxImage.Information); return; }
                foreach (var g in found) AddGame(g);
                Folders.Save(mod.Files, found.Select(g => g.Dir));
                Refresh();
            }
        }

        async void CheckUpdates()
        {
            if (busy) return;
            var status = Find<TextBlock>("Status");
            var buttons = new[] { "Install", "Uninstall" }.Select(Find<Button>).ToList();
            busy = true; buttons.ForEach(b => b.IsEnabled = false);
            mod.Notes.Clear();
            string say = "";
            try
            {
                status.Text = "正在检查更新……";
                Patch p;
                try { p = await Task.Run(() => mod.Up.Check()); }
                catch (Exception ex) { say = "检查更新失败（连不上更新服务器），也可以到网盘下载最新的完整安装包"; status.ToolTip = ex.Message; return; }
                var behind = games.Where(g => mod.Behind(g)).ToList();
                if (p == null && behind.Count == 0) { say = "已经是最新版本 v" + mod.Version; return; }
                if (p != null)
                {
                    if (MessageBox.Show(win, "发现新版本 v" + p.Version + "\n\n" + p.Notes + "\n\n需要下载约 " + Math.Max(1, p.Size / 1000000) + " MB，现在更新吗？", "红色警戒2 中文配音 · 更新", MessageBoxButton.YesNo) != MessageBoxResult.Yes) return;
                    status.Text = "正在下载更新……";
                    await Task.Run(() => mod.Up.Download(p, mod.Progress));
                    ShowVersion();
                }
                behind = games.Where(g => mod.Behind(g)).ToList();
                await Task.Run(() => { foreach (var g in behind) mod.Apply(g, mod.Installed(g)); });
                say = behind.Count > 0 ? "更新完成，可以启动游戏了" : "更新已下载，点“安装 / 更新”装进游戏";
            }
            catch (UnauthorizedAccessException) { say = "更新没有完成：没有写入权限，请右键安装程序，选“以管理员身份运行”"; }
            catch (Exception ex) { say = "更新没有完成，可以稍后再试"; MessageBox.Show(win, ex.Message, "更新没有完成"); }
            finally
            {
                buttons.ForEach(b => b.IsEnabled = true); busy = false;
                Refresh();
                if (say != "") status.Text = say;
                if (mod.Notes.Count > 0) MessageBox.Show(win, string.Join("\n\n", mod.Notes), "完成，有几点说明");
            }
        }

        async void Run(bool uninstall)
        {
            var pick = games.Where(g => g.Box.IsChecked == true).ToList();
            var want = uninstall ? new List<string>() : mod.Comps.Where(c => c.Box.IsChecked == true).Select(c => c.Id).ToList();
            if (pick.Count == 0) { Find<TextBlock>("Status").Text = "请先勾选一个游戏"; return; }
            if (uninstall && MessageBox.Show("把勾选的游戏恢复原样？", "全部卸载", MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            Button a = Find<Button>("Install"), b = Find<Button>("Uninstall");
            a.IsEnabled = b.IsEnabled = false; busy = true;
            string error = null;
            mod.Notes.Clear();
            try { await Task.Run(() => { foreach (var g in pick) mod.Apply(g, want); }); }
            catch (UnauthorizedAccessException) { error = "没有写入权限。请右键安装程序，选“以管理员身份运行”。"; }
            catch (Exception e) { error = e.Message; }
            a.IsEnabled = b.IsEnabled = true; busy = false;
            Refresh();
            Find<TextBlock>("Status").Text = error != null ? "没有完成：" + error : uninstall ? "已恢复原样" : "完成，可以启动游戏了";
            if (error != null || mod.Notes.Count > 0)
                MessageBox.Show(string.Join("\n\n", new[] { error }.Where(x => x != null).Concat(mod.Notes)), error != null ? "没有完成" : "完成，有几点说明", MessageBoxButton.OK, error != null ? MessageBoxImage.Error : MessageBoxImage.Information);
        }
    }
}
