import { Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { ToastModule } from 'primeng/toast';
import { RuntimeService } from './core/services/runtime.service';
import { HeaderComponent } from './layout/header/header.component';
import { TitlebarComponent } from './layout/titlebar/titlebar.component';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, ToastModule, ConfirmDialogModule, TitlebarComponent, HeaderComponent],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  protected readonly runtime = inject(RuntimeService);
}
