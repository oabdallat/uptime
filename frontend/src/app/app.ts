import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { ToastModule } from 'primeng/toast';
import { TitlebarComponent } from './layout/titlebar/titlebar.component';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, ToastModule, ConfirmDialogModule, TitlebarComponent],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {}
