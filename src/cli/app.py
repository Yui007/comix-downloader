"""
Main Typer CLI application.
"""

import typer
from dataclasses import replace
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
from pathlib import Path
from typing import Annotated, Optional

from rich.markup import escape

from .display import Display
from .menus import MainMenu, ChapterSelector, SettingsMenu, pick_versions
from ..api.comix import ComixAPI
from ..core.downloader import MangaDownloader, cancel_downloads
from ..core.models import OutputFormat
from ..utils.config import ConfigManager
from ..utils.logger import get_logger, setup_logging
from ..utils.comix_domains import is_comix_url

console = Console()
logger = get_logger(__name__)
app = typer.Typer(
    name="comix-downloader",
    help="🎨 Beautiful Manga Downloader CLI for comix.to",
    add_completion=False
)


class ComixDownloaderApp:
    """Main application class."""
    
    def __init__(self):
        self.config_manager = ConfigManager()
        self._setup_logging()
    
    def _setup_logging(self):
        """Setup logging based on config."""
        config = self.config_manager.get_download_config()
        setup_logging(enable=config.enable_logs)
    
    def run(self):
        """Run the interactive CLI."""
        Display.show_banner()
        
        while True:
            try:
                action = MainMenu.show()
                
                if action == "exit":
                    console.print("\n[bold cyan]👋 Goodbye! Happy reading![/]\n")
                    break
                
                elif action == "settings":
                    SettingsMenu.show(self.config_manager)
                    self._setup_logging()  # Re-apply logging settings
                
                elif action == "download":
                    self._handle_download()
                    
            except KeyboardInterrupt:
                cancel_downloads()
                console.print("\n[yellow]Interrupted. Returning to menu...[/]")
                continue
    
    def _handle_download(self):
        """Handle manga download flow."""
        url = MainMenu.get_manga_url()
        
        if not url:
            Display.error("No URL provided")
            return
        
        if not is_comix_url(url):
            Display.error("Invalid URL. Please provide a Comix manga URL")
            return
        
        try:
            # Extract manga code and fetch info
            with console.status("[bold cyan]Fetching manga information..."):
                manga_code = ComixAPI.extract_manga_code(url)
                manga = ComixAPI.get_manga_info(manga_code)
            
            if not manga:
                Display.error("Could not fetch manga information")
                return
            
            Display.show_manga_info(manga)
            
            # Fetch chapters
            with console.status("[bold cyan]Fetching chapters..."):
                chapters = ComixAPI.get_all_chapters(manga_code)
            
            if not chapters:
                Display.error("No chapters found")
                return
            
            display_limit = self.config_manager.get("chapters_display_limit", 20)
            Display.show_chapters_table(chapters, display_limit=display_limit)
            
            # Select chapters
            selected = ChapterSelector.select_chapters(chapters)
            
            if not selected:
                Display.info("No chapters selected")
                return
            
            # Get config and show current settings
            config = self.config_manager.get_download_config()
            Display.show_settings(config)
            
            console.print(f"\n[bold]Starting download of {len(selected)} chapter(s)...[/]\n")
            
            # Download with progress
            downloader = MangaDownloader(config)
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                TimeRemainingColumn(),
                console=console,
                expand=True
            ) as progress:
                
                def on_complete(chapter, success, message):
                    status = "[green]✓[/]" if success else "[red]✗[/]"
                    console.print(f"  {status} {message}")
                
                successful, failed = downloader.download_chapters(
                    manga,
                    selected,
                    progress,
                    on_chapter_complete=on_complete
                )
            
            # Show summary
            Display.show_download_summary(successful, failed, manga.title)
            
            # Show download location
            download_path = Path(config.download_path) / manga.get_safe_title()
            Display.success(f"Files saved to: {download_path.absolute()}")
            
        except Exception as e:
            Display.error(f"Download failed: {str(e)}")
            raise


def main():
    """Entry point for the CLI."""
    try:
        app_instance = ComixDownloaderApp()
        app_instance.run()
    except KeyboardInterrupt:
        cancel_downloads()
        console.print("\n[bold cyan]👋 Goodbye![/]\n")
        import sys
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]Fatal error: {e}[/]\n")
        logger.exception("Interactive CLI failed")
        return 1


@app.command()
def download(
    url: str = typer.Argument(None, help="Manga or chapter URL to download"),
    chapters: str = typer.Option(None, "--chapters", "-c", help="Chapter selection (e.g., '1-10', 'all')"),
    format: str = typer.Option(None, "--format", "-f", help="Output format: images, pdf, cbz"),
    output: str = typer.Option(None, "--output", "-o", help="Output directory"),
    headless: bool = typer.Option(None, "--headless/--no-headless", help="Run browser in headless mode"),
    group: Annotated[Optional[list[str]], typer.Option("--group", "-g", help="Preferred scanlator group; repeat to set a fallback order")] = None,
    strict_group: Annotated[bool, typer.Option("--strict-group", help="Skip chapters that no --group released")] = False,
    list_groups: Annotated[bool, typer.Option("--list-groups", help="List the available versions and exit without downloading")] = False,
    all_versions: Annotated[bool, typer.Option("--all-versions", help="Download every version of each chapter")] = False,
):
    """Download manga directly from command line."""
    if url:
        # Direct download mode
        if format and format not in {item.value for item in OutputFormat}:
            Display.error("Invalid format. Choose one of: images, pdf, cbz")
            raise typer.Exit(1)
        if strict_group and not group:
            Display.error("--strict-group needs at least one --group")
            raise typer.Exit(1)
        if all_versions and group:
            Display.error("--all-versions cannot be combined with --group")
            raise typer.Exit(1)

        config_manager = ConfigManager()
        config = config_manager.get_download_config()
        config = replace(
            config,
            output_format=OutputFormat(format) if format else config.output_format,
            download_path=output if output else config.download_path,
            headless=headless if headless is not None else config.headless,
        )
        setup_logging(enable=config.enable_logs)
        
        try:
            manga_code = ComixAPI.extract_manga_code(url)
            chapter_id = ComixAPI.extract_chapter_id(url)
            manga = ComixAPI.get_manga_info(manga_code, headless=config.headless)
            all_chapters = ComixAPI.get_all_chapters(manga_code, headless=config.headless)
            
            if chapters and chapters.lower() != "all":
                from .menus import ChapterSelector
                selected = ChapterSelector._parse_selection(chapters, all_chapters)
            elif not chapters and chapter_id is not None:
                # A chapter URL names one exact version of one chapter.
                selected = [ch for ch in all_chapters if ch.chapter_id == chapter_id]
                if not selected:
                    raise ValueError(f"Chapter {chapter_id} was not found for this manga")
            else:
                selected = all_chapters

            if list_groups:
                for ch in selected:
                    console.print(
                        f"{escape(str(ch.number))}\t{escape(ch.group_name or 'Unknown')}\t{ch.chapter_id}",
                        highlight=False,
                    )
                return

            if not all_versions:
                selected, fallback, skipped = pick_versions(selected, group or [], strict_group)
                if fallback:
                    console.print(f"[yellow]Not released by the chosen group, using another: {escape(', '.join(fallback))}[/]")
                if skipped:
                    console.print(f"[yellow]Skipped, not released by the chosen group: {escape(', '.join(skipped))}[/]")
            if not selected:
                raise ValueError("No matching chapters")
            
            downloader = MangaDownloader(config)
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                TimeRemainingColumn(),
                console=console
            ) as progress:
                successful, failed = downloader.download_chapters(
                    manga, selected, progress
                )
            
            Display.show_download_summary(successful, failed, manga.title)
            
        except KeyboardInterrupt:
            cancel_downloads()
            console.print("\n[yellow]Interrupted by user.[/]")
            raise typer.Exit(0)
        except Exception as e:
            Display.error(str(e))
            raise typer.Exit(1)
    else:
        # Interactive mode
        main()


@app.command()
def settings():
    """Open settings menu."""
    config_manager = ConfigManager()
    SettingsMenu.show(config_manager)


if __name__ == "__main__":
    app()
